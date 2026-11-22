from datetime import date

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..portal_selectors import (
    ADD_BUTTON, ADD_FLAT_BUTTON, ADD_PLOT_BUTTON, DISTRICT_SELECT, END_DATE_INPUT,
    FLAT_NO_INPUT, PLOT_NO_INPUT, SRO_SELECT, START_DATE_INPUT, SUBDIVISION_NO_INPUT,
    SURVEY_NO_INPUT, VILLAGE_SELECT, ZONE_SELECT,
)
from ..result.clamp import _clamp
from ..result.read_availability_popup import _read_availability_popup
from ..save_debug_screenshot import _save_debug_screenshot
from .ensure_dates import _ensure_dates
from .pick_date import _pick_date
from .select_field import _select_field


def _fill_survey_style_search(page, payload: dict, include_plot_flat: bool) -> None:
    """Fills the shared Zone/District/SRO/Village + Period + Survey No/Sub
    Division fields - used by both the default Survey Number mode and the
    Plot/Flat Number mode, which layers two extra optional "Add" rows on
    top of this exact same form."""
    zone = payload.get("zone", "")
    district = payload.get("district", "")
    sro = payload.get("sro", "")
    village = payload.get("village", "")
    if not all([zone, district, sro, village]):
        raise FetchError("zone, district, sro, and village are all required", 400)

    zone_code = payload.get("zone_code", "")
    district_code = payload.get("district_code", "")
    sro_code = payload.get("sro_code", "")
    village_code = payload.get("village_code", "")

    try:
        start_date = date.fromisoformat(payload["ec_start_date"])
        end_date = date.fromisoformat(payload["ec_end_date"])
    except (KeyError, ValueError) as e:
        raise FetchError(f"Invalid date fields: {e}", 400)

    try:
        _select_field(page.locator(ZONE_SELECT), zone_code, zone)
    except PlaywrightTimeoutError:
        debug_path = _save_debug_screenshot(page, "zone_not_found")
        raise FetchError(f"Could not find zone option matching '{zone}'. Debug screenshot: {debug_path}", 400)

    try:
        _select_field(page.locator(DISTRICT_SELECT), district_code, district)
    except PlaywrightTimeoutError:
        debug_path = _save_debug_screenshot(page, "district_not_found")
        raise FetchError(f"Could not find district option matching '{district}'. Debug screenshot: {debug_path}", 400)

    try:
        _select_field(page.locator(SRO_SELECT), sro_code, sro)
    except PlaywrightTimeoutError:
        debug_path = _save_debug_screenshot(page, "sro_not_found")
        raise FetchError(f"Could not find SRO option matching '{sro}'. Debug screenshot: {debug_path}", 400)

    _pick_date(page, START_DATE_INPUT, start_date)
    _pick_date(page, END_DATE_INPUT, end_date)

    try:
        _select_field(page.locator(VILLAGE_SELECT), village_code, village)
    except PlaywrightTimeoutError:
        debug_path = _save_debug_screenshot(page, "village_not_found")
        raise FetchError(f"Could not find village option matching '{village}'. Debug screenshot: {debug_path}", 400)

    page.locator(SURVEY_NO_INPUT).fill(payload.get("survey_no", ""))

    if payload.get("sub_division"):
        try:
            page.locator(SUBDIVISION_NO_INPUT).fill(payload["sub_division"], timeout=3000)
        except Exception:
            print("[warn] could not find Subdivision No. field - update selector once confirmed")

    # Selecting Village (likely an UpdatePanel-style postback) has been
    # observed to silently clear the date fields filled earlier, even
    # though _pick_date already verified them right after filling -
    # something between then and here wipes them back to blank. Re-verify
    # (and re-fill if needed) immediately before submitting, rather than
    # trusting a fill from several steps ago to have survived.
    _pick_date(page, START_DATE_INPUT, start_date)
    _pick_date(page, END_DATE_INPUT, end_date)

    page.locator(ADD_BUTTON).click()
    page.wait_for_timeout(800)
    avail = _read_availability_popup(page)
    if avail:
        start_date, end_date = _clamp(start_date, end_date, avail)
        payload["ec_start_date"], payload["ec_end_date"] = start_date.isoformat(), end_date.isoformat()
        _pick_date(page, START_DATE_INPUT, start_date)
        _pick_date(page, END_DATE_INPUT, end_date)
    # The Add button has been seen to clear EC End Date - fill it back.
    _ensure_dates(page, start_date, end_date)

    if include_plot_flat:
        if payload.get("plot_no"):
            try:
                page.locator(PLOT_NO_INPUT).fill(payload["plot_no"], timeout=3000)
                page.locator(ADD_PLOT_BUTTON).click(timeout=3000)
            except Exception:
                print("[warn] could not find Plot No. field/button - update selector once confirmed")

        if payload.get("flat_no"):
            try:
                page.locator(FLAT_NO_INPUT).fill(payload["flat_no"], timeout=3000)
                page.locator(ADD_FLAT_BUTTON).click(timeout=3000)
            except Exception:
                print("[warn] could not find Flat No. field/button - update selector once confirmed")
