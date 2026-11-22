from fastapi import APIRouter
from pydantic import BaseModel

from core import session_store
from core.errors import FetchError, to_http_exception
from services import waqf_service

router = APIRouter(prefix="/api/waqf", tags=["waqf"])


class StartRequest(BaseModel):
    district: str = ""
    taluk: str = ""
    village: str = ""
    district_code: str = ""
    taluk_code: str = ""
    village_code: str = ""
    survey_no: str
    sub_division: str = ""


class SessionRequest(BaseModel):
    session_id: str


class SearchRequest(BaseModel):
    session_id: str
    captcha_text: str


@router.post("/start")
async def start(payload: StartRequest):
    session_store.cleanup_stale_sessions()
    sid = session_store.create_session()
    state = session_store.get_state(sid)
    try:
        result = await session_store.run_in_session(sid, waqf_service.start, state, payload.model_dump())
    except FetchError as e:
        session_store.close_session(sid)
        raise to_http_exception(e)
    return {"session_id": sid, **result}


@router.post("/captcha")
async def captcha(payload: SessionRequest):
    try:
        state = session_store.get_state(payload.session_id)
        return await session_store.run_in_session(payload.session_id, waqf_service.new_captcha, state)
    except FetchError as e:
        raise to_http_exception(e)


@router.post("/search")
async def search(payload: SearchRequest):
    try:
        state = session_store.get_state(payload.session_id)
        result = await session_store.run_in_session(payload.session_id, waqf_service.search, state, payload.captcha_text)
    except FetchError as e:
        raise to_http_exception(e)
    if result.get("status") != "captcha_wrong":
        session_store.close_session(payload.session_id)
    return result