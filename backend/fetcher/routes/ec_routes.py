from fastapi import APIRouter
from pydantic import BaseModel, Field

from core import session_store
from core.http import file_response, run_blocking, run_step, start_flow
from services import ec_loans, ec_service

router = APIRouter(prefix="/api/ec", tags=["ec"])


@router.get("/hierarchy")
async def hierarchy():
    return ec_service.get_hierarchy()


@router.get("/villages")
async def villages(zone: str, district: str, sro: str):
    return await run_blocking(ec_service.get_villages, zone, district, sro)


@router.get("/find-village")
async def find_village(name: str, district_hint: str = ""):
    """Zone, district and SRO a village is registered under, from the cached village lists only."""
    return await run_blocking(ec_service.find_village, name, district_hint)


@router.get("/other-offices")
async def other_offices(zone_code: str, district_code: str, sro_code: str, village_code: str = "", village: str = ""):
    """Other offices that list the same village (an office split or a village moved): the rest of its EC is there."""
    return await run_blocking(ec_service.other_offices, zone_code, district_code, sro_code, village_code, village)


@router.get("/document-sros")
async def document_sros():
    return ec_service.get_document_sros()


class ExtraSurvey(BaseModel):
    survey_no: str = ""
    sub_division: str = ""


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
    include_parent_surveys: bool = True    # also search 148/1 and 148 for 148/1A (same captcha)
    # A joint EC: other surveys of the same village searched with this one (same captcha), at most 7.
    extra_surveys: list[ExtraSurvey] = Field(default_factory=list, max_length=7)
    plot_no: str = ""
    flat_no: str = ""
    document_no: str = ""
    doc_year: str = ""
    doc_type: str = ""
    # Codes picked from /hierarchy, /villages and /document-sros skip label matching on the form.
    zone_code: str = ""
    district_code: str = ""
    sro_code: str = ""
    village_code: str = ""


class SubmitCaptchaRequest(BaseModel):
    session_id: str
    captcha_text: str = ""


@router.post("/start-search")
async def start_search(payload: StartSearchRequest):
    return await start_flow(ec_service.start_search, payload.model_dump())


@router.post("/submit-captcha")
async def submit_captcha(payload: SubmitCaptchaRequest):
    result = await run_step(payload.session_id, ec_service.submit_captcha, payload.session_id,
                            payload.captcha_text.strip())
    if result.get("status") != "retry":
        session_store.close_session(payload.session_id)
    return result


@router.get("/loans/{sid}")
async def loans(sid: str):
    """Loans (mortgages) in the fetched EC PDF and whether each was released."""
    return await run_blocking(ec_loans.analyse, ec_service.download_path(sid))


class JoinedPart(BaseModel):
    session_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    office: str = Field(min_length=1, max_length=120)


class JoinedLoansRequest(BaseModel):
    parts: list[JoinedPart] = Field(min_length=1, max_length=4)


@router.post("/loans-joined")
async def loans_joined(payload: JoinedLoansRequest):
    """One loan check over the ECs of the same survey from several offices (before and after an office change)."""
    parts = [(ec_service.download_path(p.session_id), p.office) for p in payload.parts]
    return await run_blocking(ec_loans.analyse_joined, parts)


@router.get("/download/{sid}")
async def download(sid: str):
    return file_response(ec_service.download_path(sid), filename="Encumbrance_Certificate.pdf")
