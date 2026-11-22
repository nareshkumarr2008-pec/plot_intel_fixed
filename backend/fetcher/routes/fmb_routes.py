import os

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import session_store
from core.errors import FetchError, to_http_exception
from services import fmb_service

router = APIRouter(prefix="/api/fmb", tags=["fmb"])


class StartSearchRequest(BaseModel):
    district: str
    taluk: str
    village: str
    district_code: str = ""     # TN revenue codes from the map (e.g. 22 / 14 / 036)
    taluk_code: str = ""
    village_code: str = ""
    survey_no: str
    subdiv_no: str = "-"
    mobile_no: str = ""


class SubmitOtpRequest(BaseModel):
    session_id: str
    otp_text: str = ""


@router.get("/hierarchy")
async def hierarchy():
    return fmb_service.get_hierarchy()


@router.get("/villages")
async def villages(district: str, taluk: str):
    try:
        return await run_in_threadpool(fmb_service.get_villages, district, taluk)
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    session_store.cleanup_stale_sessions()
    sid = session_store.create_session()
    state = session_store.get_state(sid)
    try:
        result = await session_store.run_in_session(sid, fmb_service.start_search, state, payload.model_dump())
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
            payload.session_id, fmb_service.send_otp, state, payload.mobile_no.strip())
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/submit-otp")
async def submit_otp(payload: SubmitOtpRequest):
    try:
        state = session_store.get_state(payload.session_id)
        result = await session_store.run_in_session(
            payload.session_id, fmb_service.submit_otp, state, payload.otp_text.strip()
        )
    except FetchError as e:
        raise to_http_exception(e)
    session_store.close_session(payload.session_id)
    return result


@router.get("/results/{filename}")
async def get_result(filename: str):
    path = fmb_service.result_path(filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found or already downloaded.")
    return FileResponse(path, media_type="application/pdf", content_disposition_type="inline")