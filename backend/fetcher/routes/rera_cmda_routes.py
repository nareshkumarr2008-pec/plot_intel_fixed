from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.http import run_blocking
from services import rera_cmda_service

router = APIRouter(prefix="/api/rera-cmda", tags=["rera-cmda"])


class SearchRequest(BaseModel):
    authority: str = "RERA"
    query: str = ""
    kind: str = ""
    year: str = ""
    page: int = 1
    page_size: int = 12


@router.get("/status")
async def status():
    return await run_blocking(rera_cmda_service.get_status)


@router.post("/search")
async def search(payload: SearchRequest):
    return await run_blocking(
        rera_cmda_service.search_records,
        payload.authority,
        payload.query,
        payload.kind,
        payload.year,
        payload.page,
        payload.page_size,
    )


@router.post("/export")
async def export(payload: SearchRequest):
    return await run_blocking(
        rera_cmda_service.export_records,
        payload.authority,
        payload.query,
        payload.kind,
        payload.year,
    )


@router.post("/refresh")
async def refresh():
    state = rera_cmda_service.start_refresh()
    return JSONResponse(status_code=202, content=state)
