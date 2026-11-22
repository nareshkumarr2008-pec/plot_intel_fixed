"""Guideline value from tnreginet (no captcha): POST /api/guideline/lookup"""
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from core.errors import FetchError, to_http_exception
from services import guideline_service

router = APIRouter(prefix="/api/guideline", tags=["guideline"])


class LookupIn(BaseModel):
    survey_no: str
    sub_division: str = ""
    district: str = ""
    village: str = ""
    reg_district: str = ""      # from the EC step, if it ran
    sro: str = ""
    reg_village: str = ""


@router.post("/lookup")
async def lookup(payload: LookupIn):
    try:
        return await run_in_threadpool(guideline_service.lookup, payload.model_dump())
    except FetchError as e:
        raise to_http_exception(e)