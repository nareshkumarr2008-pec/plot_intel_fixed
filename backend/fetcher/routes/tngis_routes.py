"""TNGIS GI Viewer (your own login): /api/tngis/status, /login, /captcha, /submit-login, /lookup, /file/<name>."""
import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from core.errors import FetchError, to_http_exception
from core.http import file_response
from services import tngis_service as T

router = APIRouter(prefix="/api/tngis", tags=["tngis"])


async def _run(fn, *args):
    """Run in the TNGIS thread: the one logged-in browser lives there."""
    try:
        return await asyncio.get_running_loop().run_in_executor(T.EXEC, fn, *args)
    except FetchError as e:
        raise to_http_exception(e)
    except Exception as e:
        message = str(e)
        if "closed" in message.lower() or "target" in message.lower():
            raise to_http_exception(FetchError("The GI Viewer browser closed unexpectedly. Please try again.", 502))
        raise


class CaptchaIn(BaseModel):
    captcha_text: str


class LoginIn(BaseModel):
    mobile: str = ""
    password: str = ""


class RegisterStep1In(BaseModel):
    title: str
    full_name: str
    dob: str
    relation_type: str
    guardian_name: str
    gender: str
    captcha_text: str


class RegisterStep2In(BaseModel):
    country: str = "India"
    plot_door_no: str
    building_street: str
    address_1: str
    address_2: str = ""
    area: str = ""
    locality: str = ""


class RegisterMobileIn(BaseModel):
    mobile: str


class RegisterOtpIn(BaseModel):
    otp: str


class RegisterCompleteIn(BaseModel):
    mobile: str
    email: str
    password: str


class LookupIn(BaseModel):
    survey_no: str = ""
    sub_division: str = ""
    map_subdiv: str = ""
    district: str = ""
    taluk: str = ""
    village: str = ""
    lgd: str = ""
    ulpin: str = ""
    record_kind: str = ""
    directory_only: bool = False
    lat: float | None = None
    lon: float | None = None


class SurveySubdivisionsGeomIn(BaseModel):
    district_code: str
    taluk_code: str
    village_code: str
    survey_no: str


@router.get("/status")
async def status():
    return T.status()


@router.post("/login")
async def login(payload: LoginIn | None = None):
    return await _run(T.start_login, payload.mobile if payload else "", payload.password if payload else "")


@router.post("/captcha")
async def captcha():
    return await _run(T.new_captcha)


@router.post("/submit-login")
async def submit_login(payload: CaptchaIn):
    return await _run(T.submit_login, payload.captcha_text)


@router.post("/lookup")
async def lookup(payload: LookupIn):
    return await _run(T.lookup, payload.model_dump())


@router.post("/survey-subdivisions-geom")
async def survey_subdivisions_geom(payload: SurveySubdivisionsGeomIn):
    return await _run(T.survey_subdivisions_geom, payload.model_dump())


@router.post("/logout")
async def logout():
    return await _run(T.logout)


@router.post("/register/start")
async def register_start():
    return await _run(T.start_register)


@router.post("/register/captcha")
async def register_captcha():
    return await _run(T.refresh_register_captcha)


@router.post("/register/step1")
async def register_step1(payload: RegisterStep1In):
    return await _run(T.submit_register_step1, payload.model_dump())


@router.post("/register/step2")
async def register_step2(payload: RegisterStep2In):
    return await _run(T.submit_register_step2, payload.model_dump())


@router.post("/register/back")
async def register_back():
    return await _run(T.register_back)


@router.post("/register/send-otp")
async def register_send_otp(payload: RegisterMobileIn):
    return await _run(T.send_register_otp, payload.mobile)


@router.post("/register/verify-otp")
async def register_verify_otp(payload: RegisterOtpIn):
    return await _run(T.verify_register_otp, payload.otp)


@router.post("/register/complete")
async def register_complete(payload: RegisterCompleteIn):
    return await _run(T.complete_register, payload.model_dump())


@router.get("/file/{name}")
async def file(name: str):
    return file_response(T.file_path(name), media_type=None)