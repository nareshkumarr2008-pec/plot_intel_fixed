import os

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import session_store
from core.errors import FetchError, to_http_exception
from services import uploads, view_patta_service

router = APIRouter(prefix="/api/view-patta", tags=["view-patta"])


class StartSearchRequest(BaseModel):
    district: str
    taluk: str
    village: str
    district_code: str = ""     # TN revenue codes from the map (e.g. 22 / 14 / 036)
    taluk_code: str = ""
    village_code: str = ""
    mobile_no: str = ""
    search_by: str = "patta"      # "patta" | "survey"
    patta_no: str = ""
    survey_no: str = ""
    sub_division: str = ""


class SubmitOtpRequest(BaseModel):
    session_id: str
    otp_text: str = ""


@router.get("/hierarchy")
async def hierarchy():
    return view_patta_service.get_hierarchy()


@router.get("/villages")
async def villages(district: str, taluk: str):
    try:
        return await run_in_threadpool(view_patta_service.get_villages, district, taluk)
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    session_store.cleanup_stale_sessions()
    sid = session_store.create_session()
    state = session_store.get_state(sid)
    try:
        result = await session_store.run_in_session(sid, view_patta_service.start_search, state, payload.model_dump())
    except FetchError as e:
        session_store.close_session(sid)
        raise to_http_exception(e)
    return {"session_id": sid, **result}


class SendOtpRequest(BaseModel):
    session_id: str
    mobile_no: str


@router.post("/send-otp")
async def send_otp(payload: SendOtpRequest):
    try:
        state = session_store.get_state(payload.session_id)
        return await session_store.run_in_session(
            payload.session_id, view_patta_service.send_otp, state, payload.mobile_no.strip())
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/submit-otp")
async def submit_otp(payload: SubmitOtpRequest):
    try:
        state = session_store.get_state(payload.session_id)
        result = await session_store.run_in_session(
            payload.session_id, view_patta_service.submit_otp, state, payload.session_id, payload.otp_text.strip()
        )
    except FetchError as e:
        raise to_http_exception(e)
    session_store.close_session(payload.session_id)
    if result.get("status") == "success":
        try:   # extra, read-only: owner / land type / survey rows for the land report (fields are untouched)
            result["summary"] = uploads.patta_summary(result.get("raw_text", ""), result.get("rows") or [])
        except Exception as e:  # noqa: BLE001
            print(f"[view-patta] summary for the report failed (record still shown): {e}")
    return result


@router.get("/download/{sid}")
async def download(sid: str):
    path = view_patta_service.download_path(sid)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found or already downloaded.")
    return FileResponse(path, filename="Patta_Chitta_Record.pdf", media_type="application/pdf")