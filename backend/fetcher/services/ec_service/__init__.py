"""TNREGINET Encumbrance Certificate (EC) scraper service.

This package replaces the old single-file ``services/ec_service.py``: every
function lives in its own small module, grouped by topic, and EVERY name the
old module exposed (public, underscore-private, constants, compiled regexes)
is re-exported here so ``from services import ec_service`` /
``from services.ec_service import DOWNLOAD_DIR`` keep working unchanged.

Submodules import their siblings directly (never from this ``__init__``), so
there are no circular imports. Module-level caches (``_hierarchy_cache``,
``_document_sro_cache``, ``_village_index``, ``_village_index_files``) live in
the module of the function that mutates them; the copies re-exported below are
only a snapshot taken at import time - use the getter functions for live data.
"""
from datetime import date  # noqa: F401  (re-exported: old module exposed it)
from urllib.parse import urlparse  # noqa: F401
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError  # noqa: F401

from core.config import PLAYWRIGHT_HEADLESS, TNREGINET_PROXY_ORIGIN
from core.errors import FetchError

# Importing portal.config first keeps the "[ec] portal origin ..." banner the
# very first side effect, exactly once.
from .portal.config import (
    PORTAL_HOST, TNREGINET_ORIGIN, TNREGINET_HOME_URL, ORIGIN_MODE,
)
from .portal.without_query import _without_query
from .portal.watch_bypass import _watch_bypass
from .portal.open_portal import _open_portal

from .portal_selectors import (
    EC_LINK_TEXT, ZONE_SELECT, DISTRICT_SELECT, SRO_SELECT, VILLAGE_SELECT,
    START_DATE_INPUT, END_DATE_INPUT, SURVEY_NO_INPUT, SUBDIVISION_NO_INPUT,
    ADD_BUTTON, CAPTCHA_INPUT, SEARCH_BUTTON, CAPTCHA_IMAGE, SEARCH_MODE_RADIO,
    DOCUMENT_NO_INPUT, YEAR_SELECT, DOC_TYPE_SELECT, PLOT_NO_INPUT,
    ADD_PLOT_BUTTON, FLAT_NO_INPUT, ADD_FLAT_BUTTON, OK_BUTTON_TEXT,
    DOWNLOAD_LINK_TEXT,
)
from .paths import (
    DOWNLOAD_DIR, DEBUG_DIR, HIERARCHY_PATH, VILLAGE_CACHE_DIR, DOCUMENT_SRO_PATH,
)
from .save_debug_screenshot import _save_debug_screenshot

from .hierarchy.get_hierarchy import get_hierarchy, _hierarchy_cache
from .hierarchy.get_document_sros import get_document_sros, _document_sro_cache
from .hierarchy.village_cache_path import _village_cache_path
from .hierarchy.name_key import _name_key
from .hierarchy.tamil_key import _tamil_key
from .hierarchy.build_village_index import (
    _build_village_index, _village_index, _village_index_files,
)
from .hierarchy.find_village import find_village
from .hierarchy.get_villages import get_villages

from .form.wait_for_cascade import _wait_for_cascade
from .form.select_when_ready import _select_when_ready
from .form.select_by_code_when_ready import _select_by_code_when_ready
from .form.select_field import _select_field
from .form.pick_date import _pick_date, _MONTH_ABBR
from .form.open_ec_form import _open_ec_form
from .form.select_search_mode import _select_search_mode
from .form.fill_survey_style_search import _fill_survey_style_search
from .form.fill_document_search import _fill_document_search
from .form.wait_not_busy import _wait_not_busy
from .form.ensure_dates import _ensure_dates

from .result.patterns import (
    _AVAIL_RE, _MARK_RESULT_LINK_JS, _POPUP_TEXT_JS, _NIL_RE, _BAD_CAPTCHA_RE,
    _TOO_MANY_RE, _PORTAL_MSG_RE,
)
from .result.is_pdf import _is_pdf
from .result.grab_ec_pdf import _grab_ec_pdf
from .result.parse_portal_date import _parse_portal_date
from .result.read_availability_popup import _read_availability_popup
from .result.clamp import _clamp
from .result.page_answer import _page_answer
from .result.page_lines import _page_lines

from .start_search import start_search
from .captcha.submit_captcha import submit_captcha
from .download_path import download_path

__all__ = [
    "date", "urlparse", "sync_playwright", "PlaywrightTimeoutError",
    "PLAYWRIGHT_HEADLESS", "TNREGINET_PROXY_ORIGIN", "FetchError",
    "PORTAL_HOST", "TNREGINET_ORIGIN", "TNREGINET_HOME_URL", "ORIGIN_MODE",
    "_without_query", "_watch_bypass", "_open_portal",
    "EC_LINK_TEXT", "ZONE_SELECT", "DISTRICT_SELECT", "SRO_SELECT", "VILLAGE_SELECT",
    "START_DATE_INPUT", "END_DATE_INPUT", "SURVEY_NO_INPUT", "SUBDIVISION_NO_INPUT",
    "ADD_BUTTON", "CAPTCHA_INPUT", "SEARCH_BUTTON", "CAPTCHA_IMAGE", "SEARCH_MODE_RADIO",
    "DOCUMENT_NO_INPUT", "YEAR_SELECT", "DOC_TYPE_SELECT", "PLOT_NO_INPUT",
    "ADD_PLOT_BUTTON", "FLAT_NO_INPUT", "ADD_FLAT_BUTTON", "OK_BUTTON_TEXT",
    "DOWNLOAD_LINK_TEXT",
    "DOWNLOAD_DIR", "DEBUG_DIR", "HIERARCHY_PATH", "VILLAGE_CACHE_DIR", "DOCUMENT_SRO_PATH",
    "_hierarchy_cache", "_document_sro_cache", "_MONTH_ABBR",
    "_save_debug_screenshot", "_wait_for_cascade",
    "get_hierarchy", "get_document_sros", "_village_cache_path",
    "_village_index", "_village_index_files", "_name_key", "_tamil_key",
    "_build_village_index", "find_village", "get_villages",
    "_select_when_ready", "_select_by_code_when_ready", "_select_field", "_pick_date",
    "_open_ec_form", "_select_search_mode", "_fill_survey_style_search",
    "_fill_document_search", "start_search",
    "_is_pdf", "_grab_ec_pdf", "_AVAIL_RE", "_parse_portal_date",
    "_read_availability_popup", "_clamp", "_wait_not_busy", "_ensure_dates",
    "_MARK_RESULT_LINK_JS", "_POPUP_TEXT_JS", "_NIL_RE", "_BAD_CAPTCHA_RE",
    "_page_answer", "_TOO_MANY_RE", "_PORTAL_MSG_RE", "_page_lines",
    "submit_captcha", "download_path",
]
