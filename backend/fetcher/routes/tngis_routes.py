"""TNGIS GI Viewer (your own login): /api/tngis/status, /login, /captcha, /submit-login, /lookup, /file/<name>."""
import asyncio
import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core.errors import FetchError, to_http_exception
from services import tngis_service as T

router = APIRouter(prefix="/api/tngis", tags=["tngis"])


async def _run(fn, *args):
    try:
        return await asyncio.get_running_loop().run_in_executor(T.EXEC, fn, *args)
    except FetchError as e:
        raise to_http_exception(e)


class CaptchaIn(BaseModel):
    captcha_text: str


class LookupIn(BaseModel):
    survey_no: str = ""
    sub_division: str = ""
    district: str = ""
    taluk: str = ""
    village: str = ""
    lat: float | None = None
    lon: float | None = None


@router.get("/status")
async def status():
    return T.status()


@router.post("/login")
async def login():
    return await _run(T.start_login)


@router.post("/captcha")
async def captcha():
    return await _run(T.new_captcha)


@router.post("/submit-login")
async def submit_login(payload: CaptchaIn):
    return await _run(T.submit_login, payload.captcha_text)


@router.post("/lookup")
async def lookup(payload: LookupIn):
    return await _run(T.lookup, payload.model_dump())


@router.post("/logout")
async def logout():
    return await _run(T.logout)


@router.get("/file/{name}")
async def file(name: str):
    path = T.file_path(name)
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path, content_disposition_type="inline")