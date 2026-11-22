"""Upload an EC or Patta file and read it (see services/uploads.py)."""
import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from core.errors import FetchError, to_http_exception
from services import uploads

router = APIRouter(prefix="/api/upload", tags=["upload"])


class UploadRequest(BaseModel):
    kind: str = "auto"          # "ec" | "patta" | "auto"
    filename: str = "upload.pdf"
    data_base64: str


@router.post("/file")
async def upload_file(payload: UploadRequest):
    try:
        return await asyncio.get_running_loop().run_in_executor(
            None, uploads.analyse_upload, payload.kind.strip().lower(), payload.filename, payload.data_base64)
    except FetchError as e:
        raise to_http_exception(e)