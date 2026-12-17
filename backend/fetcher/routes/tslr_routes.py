import hashlib
import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core import session_store
from core.config import TSLR_ENGINE
from core.errors import FetchError, to_http_exception
from core.http import file_response, run_step, start_flow
from services import tslr_selenium_service, tslr_service

router = APIRouter(prefix="/api/tslr", tags=["tslr"])


def _svc():
    return tslr_service if TSLR_ENGINE == "playwright" else tslr_selenium_service


async def _call_tslr(coro, sid: str | None = None):
    try:
        return await coro
    except HTTPException as exc:
        code = (exc.headers or {}).get("X-Error-Code")
        if sid and code in ("captcha_required", "portal_access_denied"):
            session_store.close_session(sid)
        if code:
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "error_code": code})
        raise
    except Exception as exc:  # noqa: BLE001
        if sid:
            session_store.close_session(sid)
        return JSONResponse(status_code=500, content={"detail": f"Internal TSLR error: {exc}", "error_code": "internal_error"})


class StartSearchRequest(BaseModel):
    district: str = ""
    taluk: str = ""
    town: str = ""
    district_code: str = ""
    taluk_code: str = ""
    ward_no: str = ""
    block_no: str = ""
    survey_no: str = ""
    subdiv_no: str = ""
    mobile_no: str = ""


class ChooseRequest(BaseModel):
    session_id: str
    field: str
    value: str


class SendOtpRequest(BaseModel):
    session_id: str
    mobile_no: str


class VerifyOtpRequest(BaseModel):
    session_id: str
    otp_text: str = ""


class RefreshCaptchaRequest(BaseModel):
    session_id: str


class SubmitRequest(BaseModel):
    session_id: str
    captcha_text: str = ""


class CancelRequest(BaseModel):
    session_id: str


class SubmitOtpRequest(BaseModel):
    session_id: str
    otp_text: str = ""


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    result = await _call_tslr(start_flow(_svc().start_search, payload.model_dump()))
    if isinstance(result, dict) and result.get("status") == "captcha_required" and result.get("session_id") and not result.get("captcha_image_base64"):
        session_store.close_session(result["session_id"])
    return result


@router.get("/options/{sid}")
async def options(sid: str, field: str | None = None):
    svc = _svc()
    if hasattr(svc, "get_options"):
        return await _call_tslr(run_step(sid, svc.get_options, field), sid=sid)
    raise HTTPException(status_code=404, detail="Options endpoint is only available with Selenium TSLR.")


@router.post("/choose")
async def choose(payload: ChooseRequest):
    result = await _call_tslr(
        run_step(payload.session_id, _svc().choose, payload.field, payload.value.strip()),
        sid=payload.session_id,
    )
    if isinstance(result, dict) and result.get("status") == "captcha_required" and not result.get("captcha_image_base64"):
        session_store.close_session(payload.session_id)
    return result


@router.post("/send-otp")
async def send_otp(payload: SendOtpRequest):
    result = await _call_tslr(
        run_step(payload.session_id, _svc().send_otp, payload.mobile_no.strip()),
        sid=payload.session_id,
    )
    if isinstance(result, dict) and result.get("status") == "captcha_required" and not result.get("captcha_image_base64"):
        session_store.close_session(payload.session_id)
    return result


@router.post("/verify-otp")
async def verify_otp(payload: VerifyOtpRequest):
    svc = _svc()
    if hasattr(svc, "verify_otp"):
        return await _call_tslr(
            run_step(payload.session_id, svc.verify_otp, payload.otp_text.strip()),
            sid=payload.session_id,
        )
    raise HTTPException(status_code=404, detail="Separate OTP verification requires Selenium TSLR.")


@router.post("/refresh-captcha")
async def refresh_captcha(payload: RefreshCaptchaRequest):
    svc = _svc()
    if not hasattr(svc, "refresh_captcha"):
        raise HTTPException(status_code=404, detail="CAPTCHA refresh requires Selenium TSLR.")
    return await _call_tslr(
        run_step(payload.session_id, svc.refresh_captcha),
        sid=payload.session_id,
    )


@router.post("/submit-request")
async def submit_request(payload: SubmitRequest):
    svc = _svc()
    if not hasattr(svc, "submit_request"):
        raise HTTPException(status_code=404, detail="Separate TSLR submission requires Selenium TSLR.")
    close = True
    try:
        res = await _call_tslr(
            run_step(payload.session_id, svc.submit_request, payload.session_id, payload.captcha_text.strip()),
            sid=payload.session_id,
        )
        if isinstance(res, dict) and res.get("status") in ("captcha_required", "captcha_wrong"):
            close = False
        elif getattr(res, "status_code", 200) == 403:
            close = False
        return res
    finally:
        if close:
            session_store.close_session(payload.session_id)


@router.post("/submit-otp")
async def submit_otp(payload: SubmitOtpRequest):
    try:
        return await _call_tslr(
            run_step(payload.session_id, _svc().submit_otp, payload.session_id, payload.otp_text.strip()),
            sid=payload.session_id,
        )
    finally:
        session_store.close_session(payload.session_id)


@router.post("/cancel")
async def cancel(payload: CancelRequest):
    session_store.close_session(payload.session_id)
    return {"status": "cancelled"}


@router.get("/status/{sid}")
async def status(sid: str):
    svc = _svc()
    try:
        state = session_store.get_state(sid)
    except FetchError as e:
        saved = svc.load_session_diag(sid) if hasattr(svc, "load_session_diag") else None
        path = svc.download_path(sid)
        if os.path.exists(path):
            with open(path, "rb") as f:
                sha = hashlib.sha256(f.read()).hexdigest()
            return {
                "active": False,
                "engine": TSLR_ENGINE,
                "step": "completed",
                "pdf_available": True,
                "pdf_sha256": sha,
                "diagnostics": (saved or {}).get("diagnostics", {}),
            }
        if saved is not None:
            return {"active": False, **saved}
        raise to_http_exception(e)
    if hasattr(svc, "status_info"):
        return svc.status_info(state)
    return {"active": True, "engine": TSLR_ENGINE, "picked": state.get("picked", {})}


@router.get("/download/{sid}")
async def download(sid: str):
    path = _svc().download_path(sid)
    resp = file_response(path, filename="TSLR_Extract.pdf")
    with open(path, "rb") as f:
        raw = f.read()
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(status_code=502, detail="Stored TSLR file is not a valid government PDF.")
    resp.headers["X-PDF-SHA256"] = hashlib.sha256(raw).hexdigest()
    resp.headers["Cache-Control"] = "no-store"
    return resp
