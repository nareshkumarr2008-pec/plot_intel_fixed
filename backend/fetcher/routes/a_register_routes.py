import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import session_store
from core.errors import FetchError, to_http_exception
from services import a_register_service

router = APIRouter(prefix="/api/a-register", tags=["a-register"])


class StartSearchRequest(BaseModel):
    district: str
    taluk: str
    village: str
    district_code: str = ""
    taluk_code: str = ""
    village_code: str = ""
    survey_no: str
    sub_division: str = ""
    natham: bool = False
    mobile_no: str = ""


class SendOtpRequest(BaseModel):
    session_id: str
    mobile_no: str


class SubmitOtpRequest(BaseModel):
    session_id: str
    otp_text: str = ""


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    session_store.cleanup_stale_sessions()
    sid = session_store.create_session()
    state = session_store.get_state(sid)
    try:
        result = await session_store.run_in_session(sid, a_register_service.start_search, state, payload.model_dump())
    except FetchError as e:
        session_store.close_session(sid)
        raise to_http_exception(e)
    return {"session_id": sid, **result}


@router.post("/send-otp")
async def send_otp(payload: SendOtpRequest):
    try:
        state = session_store.get_state(payload.session_id)
        return await session_store.run_in_session(
            payload.session_id, a_register_service.send_otp, state, payload.mobile_no.strip())
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/submit-otp")
async def submit_otp(payload: SubmitOtpRequest):
    try:
        state = session_store.get_state(payload.session_id)
        result = await session_store.run_in_session(
            payload.session_id, a_register_service.submit_otp, state, payload.session_id, payload.otp_text.strip())
    except FetchError as e:
        raise to_http_exception(e)
    session_store.close_session(payload.session_id)
    return result


@router.get("/download/{sid}")
async def download(sid: str):
    path = a_register_service.download_path(sid)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found or already downloaded.")
    return FileResponse(path, filename="A_Register_Extract.pdf", media_type="application/pdf",
                        content_disposition_type="inline")