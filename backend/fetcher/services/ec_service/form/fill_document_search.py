from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..portal_selectors import DOC_TYPE_SELECT, DOCUMENT_NO_INPUT, SRO_SELECT, YEAR_SELECT
from ..save_debug_screenshot import _save_debug_screenshot
from .select_field import _select_field


def _fill_document_search(page, payload: dict) -> None:
    """Document Number mode: a standalone sub-form - statewide SRO pick
    (its own flat option list, see get_document_sros()) plus Document No,
    Year, and Document Type. No Zone/District/Village/date-range/Add step."""
    sro = payload.get("sro", "")
    document_no = payload.get("document_no", "")
    doc_year = payload.get("doc_year", "")
    doc_type = payload.get("doc_type", "")
    if not all([sro, document_no, doc_year, doc_type]):
        raise FetchError("sro, document_no, doc_year, and doc_type are all required", 400)

    sro_code = payload.get("sro_code", "")

    try:
        _select_field(page.locator(SRO_SELECT), sro_code, sro)
    except PlaywrightTimeoutError:
        debug_path = _save_debug_screenshot(page, "document_sro_not_found")
        raise FetchError(f"Could not find SRO option matching '{sro}'. Debug screenshot: {debug_path}", 400)

    page.locator(DOCUMENT_NO_INPUT).fill(document_no)

    try:
        page.locator(YEAR_SELECT).select_option(value=doc_year)
    except Exception:
        raise FetchError(f"Could not select year '{doc_year}'.", 400)

    try:
        page.locator(DOC_TYPE_SELECT).select_option(value=doc_type)
    except Exception:
        raise FetchError(f"Could not select document type '{doc_type}'.", 400)
