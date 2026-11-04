import os

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import session_store
from core.errors import FetchError, to_http_exception
from services import ec_service

router = APIRouter(prefix="/api/ec", tags=["ec"])


@router.get("/hierarchy")
async def hierarchy():
    return ec_service.get_hierarchy()


@router.get("/villages")
async def villages(zone: str, district: str, sro: str):
    try:
        return await run_in_threadpool(ec_service.get_villages, zone, district, sro)
    except FetchError as e:
        raise to_http_exception(e)


@router.get("/find-village")
async def find_village(name: str, district_hint: str = ""):
    """Which zone/district/SRO is this village registered under? Searches cached village lists only."""
    try:
        return await run_in_threadpool(ec_service.find_village, name, district_hint)
    except FetchError as e:
        raise to_http_exception(e)


@router.get("/document-sros")
async def document_sros():
    return ec_service.get_document_sros()


class StartSearchRequest(BaseModel):
    search_mode: str = "survey"
    zone: str = ""
    district: str = ""
    sro: str = ""
    village: str = ""
    ec_start_date: str = ""
    ec_end_date: str = ""
    survey_no: str = ""
    sub_division: str = ""
    plot_no: str = ""
    flat_no: str = ""
    document_no: str = ""
    doc_year: str = ""
    doc_type: str = ""
    # Optional: the exact internal codes for the above, if the caller picked
    # them from GET /hierarchy + /villages + /document-sros (which is what
    # the client's dropdowns do). When present, selection skips live
    # label-text matching entirely - see ec_service._select_field().
    zone_code: str = ""
    district_code: str = ""
    sro_code: str = ""
    village_code: str = ""


class SubmitCaptchaRequest(BaseModel):
    session_id: str
    captcha_text: str = ""


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    session_store.cleanup_stale_sessions()
    sid = session_store.create_session()
    state = session_store.get_state(sid)
    try:
        result = await session_store.run_in_session(sid, ec_service.start_search, state, payload.model_dump())
    except FetchError as e:
        session_store.close_session(sid)
        raise to_http_exception(e)
    return {"session_id": sid, **result}


@router.post("/submit-captcha")
async def submit_captcha(payload: SubmitCaptchaRequest):
    try:
        state = session_store.get_state(payload.session_id)
        result = await session_store.run_in_session(
            payload.session_id, ec_service.submit_captcha, state, payload.session_id, payload.captcha_text.strip()
        )
    except FetchError as e:
        raise to_http_exception(e)
    if result.get("status") != "retry":
        session_store.close_session(payload.session_id)
    return result


@router.get("/loans/{sid}")
async def loans(sid: str):
    """Read the fetched EC PDF and list loans (mortgages) and whether they were released."""
    import asyncio
    from services import ec_loans
    try:
        return await asyncio.get_running_loop().run_in_executor(
            None, ec_loans.analyse, ec_service.download_path(sid))
    except FetchError as e:
        raise to_http_exception(e)


@router.get("/download/{sid}")
async def download(sid: str):
    path = ec_service.download_path(sid)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found or already downloaded.")
    return FileResponse(path, filename="Encumbrance_Certificate.pdf", media_type="application/pdf",
                        content_disposition_type="inline")