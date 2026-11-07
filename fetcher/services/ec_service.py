import time
import base64
import json
import os
import re
from datetime import date
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.config import PLAYWRIGHT_HEADLESS, TNREGINET_PROXY_ORIGIN
from core.errors import FetchError

# TNREGINET's raw portal URL (no locale param) renders the EC form in Tamil,
# and its Zone/District/SRO/Village <option> text is Tamil too - so a typed
# English place name can never match it (that's why this used to be hardcoded
# to one numeric-code combo). Entering via ?UserLocaleID=en instead renders
# the SAME form - confirmed live, identical element ids in both languages
# (#cmb_Zone, #cmb_District, #cmb_SroName, #cmb_Village, #txt_PeriodStartDt/
# EndDt, #txt_SurveyNo, #txt_SubDivisionNo, #txt_Captcha, #btn_AddSurvey,
# #btn_SearchDoc, #captcha) - but with real English district/SRO/village
# names in the dropdowns, which is what makes generalized text matching
# actually possible here, same as vptax/guideline_value/view_patta/fmb.
PORTAL_HOST = "tnreginet.gov.in"
TNREGINET_ORIGIN = TNREGINET_PROXY_ORIGIN or f"https://{PORTAL_HOST}"
TNREGINET_HOME_URL = f"{TNREGINET_ORIGIN}/portal/?UserLocaleID=en"
ORIGIN_MODE = "PROXY" if TNREGINET_PROXY_ORIGIN else "DIRECT"

print(f"[ec] portal origin = {TNREGINET_ORIGIN} ({ORIGIN_MODE})", flush=True)


def _without_query(url: str) -> str:
    return url.split("?", 1)[0]


def _watch_bypass(page) -> None:
    if not TNREGINET_PROXY_ORIGIN:
        return
    reported: set[str] = set()

    def on_request(request):
        if urlparse(request.url).hostname != PORTAL_HOST or len(reported) >= 10:
            return
        target = _without_query(request.url)
        if target not in reported:
            reported.add(target)
            print(f"[ec] WARNING request bypassed the proxy and went direct: {target}", flush=True)

    page.on("request", on_request)


def _open_portal(page, purpose: str) -> None:
    _watch_bypass(page)
    print(f"[ec] {purpose}: opening {TNREGINET_HOME_URL} ({ORIGIN_MODE})", flush=True)
    try:
        response = page.goto(TNREGINET_HOME_URL, timeout=90000)
    except Exception as e:
        reason = str(e).splitlines()[0] if str(e) else type(e).__name__
        print(f"[ec] {purpose}: navigation failed: {type(e).__name__}: {reason}", flush=True)
        raise
    status = response.status if response else None
    landed_host = urlparse(page.url).hostname
    print(f"[ec] {purpose}: landed on {_without_query(page.url)} status={status}", flush=True)
    if status is not None and status >= 400:
        print(f"[ec] WARNING {purpose}: portal responded HTTP {status}", flush=True)
    if TNREGINET_PROXY_ORIGIN and landed_host != urlparse(TNREGINET_PROXY_ORIGIN).hostname:
        print(f"[ec] WARNING {purpose}: left the proxy, now on {landed_host}", flush=True)

EC_LINK_TEXT = "View/Download Encumbrance Certificate @ Free of Cost"

ZONE_SELECT = "#cmb_Zone"
DISTRICT_SELECT = "#cmb_District"
SRO_SELECT = "#cmb_SroName"
VILLAGE_SELECT = "#cmb_Village"
START_DATE_INPUT = "#txt_PeriodStartDt"
END_DATE_INPUT = "#txt_PeriodEndDt"
SURVEY_NO_INPUT = "#txt_SurveyNo"
SUBDIVISION_NO_INPUT = "#txt_SubDivisionNo"
ADD_BUTTON = "#btn_AddSurvey"
CAPTCHA_INPUT = "#txt_Captcha"
SEARCH_BUTTON = "#btn_SearchDoc"
CAPTCHA_IMAGE = "#captcha"

# The "Search By" radio group (name="DOC_SEARCH") - confirmed live via
# scripts/map_ec_search_modes.py. Only these 3 are exposed to the client;
# WADR_BLOCK_WISE ("Ward/Block Number") and PR_DOC_WISE aren't offered.
SEARCH_MODE_RADIO = {
    "survey": "#YEAR_WISE",
    "document": "#DOC_WISE",
    "plot_flat": "#PLOT_FLAT_WISE",
}

# Document Number mode fields - a completely different, simpler sub-form:
# no Zone/District/Village/date-range, just a statewide SRO pick (its own
# flat #cmb_SroName option list, NOT the Zone/District-cascaded one - see
# get_document_sros()) plus Document No/Year/Type.
DOCUMENT_NO_INPUT = "#txt_DocumentNo"
YEAR_SELECT = "#cmb_Year"
DOC_TYPE_SELECT = "#cmb_doc_type"

# Plot/Flat Number mode is the Survey Number form plus two optional extra
# "Add" rows layered on top of the same survey_no/sub_division fields.
PLOT_NO_INPUT = "#txt_PlotNo"
ADD_PLOT_BUTTON = "#btn_AddPlotDtl"
FLAT_NO_INPUT = "#txt_FlatNo"
ADD_FLAT_BUTTON = "#btn_AddFlatDtl"

# Confirmed live against a real successful search: the "Acknowledgement -
# Your PDF has been generated successfully!" page shows a "Click here" link
# (styled as a link; "to download PDF" alongside it is plain text, not part
# of the link's accessible name) and an "OK" button.
OK_BUTTON_TEXT = "OK"
DOWNLOAD_LINK_TEXT = "Click here"

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "ec")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

DEBUG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "debug")
os.makedirs(DEBUG_DIR, exist_ok=True)

# Zone -> District -> SRO tree, harvested once from the live English-locale
# form via scripts/harvest_ec_codes.py (real codes + labels, not hand-typed
# guesses like the old POC's ec_data.js). Refresh by re-running that script
# whenever TNREGINET's own hierarchy changes (rare - administrative
# boundaries, not something that needs live polling).
HIERARCHY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "ec_tn_hierarchy.json")

# Villages are NOT pre-harvested (tens of thousands statewide) - fetched
# lazily per-SRO on first request and cached here indefinitely.
VILLAGE_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "ec_villages_cache")
os.makedirs(VILLAGE_CACHE_DIR, exist_ok=True)

# Document Number mode's flat, statewide SRO list - harvested once via
# scripts/harvest_ec_document_sros.py (638 offices, refresh only if
# TNREGINET's own SRO list changes).
DOCUMENT_SRO_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "ec_document_sros.json")

_hierarchy_cache: dict | None = None
_document_sro_cache: list[dict] | None = None

_MONTH_ABBR = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}


def _save_debug_screenshot(page, label: str) -> str:
    debug_path = os.path.join(DEBUG_DIR, f"ec_{label}.png")
    try:
        page.screenshot(path=debug_path, full_page=True)
    except Exception:
        pass
    return debug_path


def _wait_for_cascade(page, select_locator, previous_count: int, timeout_ms: int = 15000) -> None:
    """Waits until this <select>'s option count changes from previous_count,
    i.e. the AJAX cascade triggered by the parent selection has landed."""
    page.wait_for_function(
        """([el, prev]) => el.options.length !== prev""",
        arg=[select_locator.element_handle(), previous_count],
        timeout=timeout_ms,
    )


def get_hierarchy() -> dict:
    global _hierarchy_cache
    if _hierarchy_cache is None:
        with open(HIERARCHY_PATH, "r", encoding="utf-8") as f:
            _hierarchy_cache = json.load(f)
    return _hierarchy_cache


def get_document_sros() -> list[dict]:
    global _document_sro_cache
    if _document_sro_cache is None:
        with open(DOCUMENT_SRO_PATH, "r", encoding="utf-8") as f:
            _document_sro_cache = json.load(f)
    return _document_sro_cache


def _village_cache_path(zone_value: str, district_value: str, sro_value: str) -> str:
    key = f"{zone_value}_{district_value}_{sro_value}".replace(":", "-").replace("/", "-").replace(" ", "_")
    return os.path.join(VILLAGE_CACHE_DIR, f"{key}.json")


# ---------------------------------------------------------------------------
# Village -> SRO lookup (cache only, never scrapes)
# A revenue village is often registered at an SRO that is NOT named after its
# taluk (e.g. Vilathuppatti, Illupur taluk -> Annavasal SRO). This searches the
# cached SRO village lists so a caller can pre-select zone/district/SRO/village.
# ---------------------------------------------------------------------------
_village_index: list[dict] | None = None
_village_index_files = -1


def _name_key(s: str) -> str:
    # Original English matching - unchanged.
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())
    s = re.sub(r"[^a-z]", "", s).replace("y", "i")          # Vilathuppatty ~ Vilathuppatti
    return re.sub(r"(.)\1+", r"\1", s)                     # Illuppur ~ Iluppur


def _tamil_key(s: str) -> str:
    # Used ONLY when the searched name is written in Tamil (from a Tamil Patta):
    # துத்துக்குடி -> sound-alike key that also matches "Thuthugudi". See services/tamil.py.
    from services.tamil import match_key
    return match_key(s)


def _build_village_index() -> list[dict]:
    global _village_index, _village_index_files
    files = os.listdir(VILLAGE_CACHE_DIR) if os.path.isdir(VILLAGE_CACHE_DIR) else []
    if _village_index is not None and len(files) == _village_index_files:
        return _village_index
    index = []
    for zone_code, zone in get_hierarchy().items():
        for district_code, district in zone.get("districts", {}).items():
            for sro_code, sro in district.get("sros", {}).items():
                path = _village_cache_path(zone_code, district_code, sro_code)
                if not os.path.exists(path):
                    continue
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        villages = json.load(f)
                except (OSError, ValueError):
                    continue
                for v in villages:
                    index.append({
                        "zone_code": zone_code, "zone": zone.get("label", ""),
                        "district_code": district_code, "district": district.get("label", ""),
                        "sro_code": sro_code, "sro": sro.get("label", ""),
                        "village_code": v.get("value", ""), "village": v.get("label", ""),
                        "_key": _name_key(v.get("label", "")),
                        "_tkey": _tamil_key(v.get("label", "")),
                    })
    _village_index, _village_index_files = index, len(files)
    return index


def find_village(name: str, district_hint: str = "", limit: int = 8) -> dict:
    from difflib import SequenceMatcher
    from services.tamil import has_tamil
    tamil = has_tamil(name)                       # Tamil name (from a Tamil Patta) -> Tamil-aware keys
    keyf, field = (_tamil_key, "_tkey") if tamil else (_name_key, "_key")
    key = keyf(name)
    if len(key) < 3:
        raise FetchError("name must have at least 3 letters", 400)
    hint = keyf(district_hint)
    scored = []
    for row in _build_village_index():
        score = SequenceMatcher(None, key, row[field]).ratio()
        if score < 0.75:
            continue
        dkey = keyf(row["district"])
        in_district = bool(hint) and (dkey.startswith(hint[:6]) or hint.startswith(dkey[:6]))
        scored.append((score + (0.1 if in_district else 0), score, in_district, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    matches = [{**{k: v for k, v in r.items() if k != "_key"}, "score": round(sc, 3), "in_hint_district": ind}
               for _, sc, ind, r in scored[:limit]]
    for m in matches:
        m.pop("_tkey", None)
    return {"query": name, "district_hint": district_hint, "matches": matches,
            "indexed_villages": len(_village_index or [])}


def get_villages(zone_value: str, district_value: str, sro_value: str) -> list[dict]:
    cache_path = _village_cache_path(zone_value, district_value, sro_value)
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_context().new_page()
            _open_portal(page, "get_villages")

            try:
                page.locator("#MobileAppModal").get_by_text("×").click(timeout=3000)
            except PlaywrightTimeoutError:
                pass

            page.locator("a").filter(has_text=EC_LINK_TEXT).click()

            zone_select = page.locator(ZONE_SELECT)
            district_select = page.locator(DISTRICT_SELECT)
            sro_select = page.locator(SRO_SELECT)
            village_select = page.locator(VILLAGE_SELECT)

            prev = district_select.locator("option").count()
            zone_select.select_option(zone_value)
            _wait_for_cascade(page, district_select, prev)

            prev = sro_select.locator("option").count()
            district_select.select_option(district_value)
            _wait_for_cascade(page, sro_select, prev)

            prev = village_select.locator("option").count()
            sro_select.select_option(sro_value)
            _wait_for_cascade(page, village_select, prev)

            villages = [
                {"value": o.get_attribute("value"), "label": o.inner_text().strip()}
                for o in village_select.locator("option").all()
                if (o.get_attribute("value") or "") and "select" not in o.inner_text().strip().lower()
            ]
            browser.close()
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed to fetch villages: {e}", 502)

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(villages, f, ensure_ascii=False)
    return villages


def _select_when_ready(select_locator, label_text: str, timeout: int = 15000) -> None:
    """Case-insensitive substring match against the live option text - the
    same proven fix already used by vptax/guideline_value/view_patta/fmb.
    Only safe here now that entry is via ?UserLocaleID=en, confirmed to
    render these dropdowns' option text in English rather than Tamil."""
    escaped = re.escape(label_text.strip())
    option_locator = select_locator.locator("option").filter(has_text=re.compile(escaped, re.IGNORECASE))
    option_locator.first.wait_for(state="attached", timeout=timeout)
    exact_text = option_locator.first.inner_text().strip()
    select_locator.select_option(label=exact_text)


def _select_by_code_when_ready(select_locator, code: str, timeout: int = 15000) -> None:
    """Same cascade-tolerant wait as _select_when_ready, keyed on the exact
    internal value code (from the harvested hierarchy) instead of live
    label-text search - skips the text-matching entirely once we already
    know the code, since the frontend picked this option from that same
    harvested data."""
    option_locator = select_locator.locator(f'option[value="{code}"]')
    option_locator.wait_for(state="attached", timeout=timeout)
    select_locator.select_option(value=code)


def _select_field(select_locator, code: str, label: str, timeout: int = 15000) -> None:
    """Fast path: select by the harvested code directly, if we have one.
    Falls back to live label-text matching if no code was sent, or if that
    specific code no longer resolves (e.g. TNREGINET's internal codes moved
    since the last harvest) - never silently fails just because the fast
    path did."""
    if code:
        try:
            _select_by_code_when_ready(select_locator, code, timeout)
            return
        except PlaywrightTimeoutError:
            pass
    _select_when_ready(select_locator, label, timeout)


def _pick_date(page, field_selector: str, target_date: date) -> None:
    date_str = f"{target_date.day:02d}-{_MONTH_ABBR[target_date.month]}-{target_date.year}"
    box = page.locator(field_selector)
    box.click()
    box.fill(date_str)
    page.keyboard.press("Escape")

    if date_str not in box.input_value():
        # This portal's calendar widget sometimes treats Escape as CANCEL
        # (reverting the just-typed value) rather than just closing the
        # popup - retry once, committing with Tab instead, before giving up.
        box.click()
        box.fill(date_str)
        page.keyboard.press("Tab")

    actual_value = box.input_value()
    if date_str not in actual_value:
        raise FetchError(
            f"TNREGINET did not accept '{date_str}' in field '{field_selector}' "
            f"(it shows '{actual_value}' instead). Please try the search again.",
            502,
        )


def _open_ec_form(state: dict):
    try:
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=PLAYWRIGHT_HEADLESS, slow_mo=0 if PLAYWRIGHT_HEADLESS else 300)
        context = browser.new_context()
        page = context.new_page()
    except Exception as e:
        raise FetchError(f"Could not launch browser: {e}", 500)

    state["playwright"] = pw
    state["browser"] = browser
    state["context"] = context
    state["page"] = page

    try:
        _open_portal(page, "start_search")

        try:
            page.locator("#MobileAppModal").get_by_text("×").click(timeout=4000)
        except PlaywrightTimeoutError:
            pass

        page.locator("a").filter(has_text=EC_LINK_TEXT).click()
    except PlaywrightTimeoutError as e:
        raise FetchError(f"TNREGINET did not respond in time. Please try again. ({e})", 502)
    except Exception as e:
        raise FetchError(f"Failed to open the EC search form: {e}", 502)

    return page


def _select_search_mode(page, search_mode: str) -> None:
    radio_selector = SEARCH_MODE_RADIO.get(search_mode)
    if not radio_selector:
        raise FetchError(
            f"Invalid search_mode '{search_mode}' - expected one of {sorted(SEARCH_MODE_RADIO)}", 400
        )
    page.locator(radio_selector).click(timeout=15000)

    # Clicking this radio triggers TNREGINET's own async reload of the whole
    # search form section (confirmed live via network capture - a POST like
    # actionVal=openDocSearchYearWise that reloads divId=searchComponentSection
    # with every field reset). If we proceed to fill the form before that
    # reload lands, it silently replaces the section underneath us - wiping
    # out whatever we just selected and orphaning the Zone/District cascade
    # that was already in flight. That race, not TNREGINET being slow or
    # blocking us, was the actual cause of the District dropdown never
    # appearing to update. Waiting for the page to go network-idle here
    # (rather than for one specific named request) covers whichever reload
    # each of the three search modes happens to trigger.
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeoutError:
        pass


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


def start_search(state: dict, payload: dict) -> dict:
    search_mode = payload.get("search_mode", "survey")

    page = _open_ec_form(state)

    try:
        _select_search_mode(page, search_mode)

        if search_mode == "document":
            _fill_document_search(page, payload)
        else:
            _fill_survey_style_search(page, payload, include_plot_flat=(search_mode == "plot_flat"))
            try:
                state["ec_dates"] = (date.fromisoformat(payload["ec_start_date"]),
                                     date.fromisoformat(payload["ec_end_date"]))
            except Exception:
                pass

        captcha_locator = page.locator(CAPTCHA_IMAGE)
        captcha_locator.wait_for(state="visible", timeout=15000)
        captcha_bytes = captcha_locator.screenshot()
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed while filling form: {e}", 500)

    out = {"captcha_image_base64": base64.b64encode(captcha_bytes).decode("utf-8")}
    if state.get("ec_dates"):
        out["ec_start_date"], out["ec_end_date"] = (d.isoformat() for d in state["ec_dates"])
    return out


def _is_pdf(resp) -> bool:
    try:
        ctype = (resp.headers.get("content-type") or "").lower()
        disp = (resp.headers.get("content-disposition") or "").lower()
    except Exception:
        return False
    return "application/pdf" in ctype or ".pdf" in disp


def _grab_ec_pdf(page, context, download_link, pdf_path: str, wait_s: int = 45) -> str:
    """Click "Click here" and save the EC PDF, whichever way TNREGINET sends it.

    TNREGINET opens the EC in a new tab. Headless Chromium turns that into a
    download, but a VISIBLE Chrome (PLAYWRIGHT_HEADLESS=false) shows the PDF in
    its built-in viewer, so no "download" event ever fires. So we listen for
    three things at once: a download, a PDF response on any tab, or a new tab
    whose URL we can fetch ourselves with the same session cookies.
    """
    downloads, pdf_responses, popups = [], [], []
    on_download = lambda d: downloads.append(d)
    on_response = lambda r: pdf_responses.append(r) if _is_pdf(r) else None
    on_page = lambda p: (popups.append(p), p.on("download", on_download))

    page.on("download", on_download)
    context.on("response", on_response)
    context.on("page", on_page)
    try:
        download_link.click()
        deadline = time.time() + wait_s
        while time.time() < deadline:
            if downloads:
                downloads[0].save_as(pdf_path)
                return "download"
            for r in pdf_responses:
                try:
                    body = r.body()
                    if body[:4] == b"%PDF":
                        open(pdf_path, "wb").write(body)
                        return "pdf viewer"
                except Exception:
                    pass
            page.wait_for_timeout(500)

        # Last try: fetch the new tab's URL ourselves (same cookies).
        for p in popups:
            url = p.url or ""
            if url.startswith("http"):
                try:
                    r = context.request.get(url, timeout=30000)
                    body = r.body()
                    if body[:4] == b"%PDF":
                        open(pdf_path, "wb").write(body)
                        return "refetched tab"
                except Exception as e:
                    print(f"[ec] refetch of {url} failed: {e}", flush=True)

        # Nothing worked: explain what we saw.
        shots = [_save_debug_screenshot(page, "no_download_after_click")]
        for i, p in enumerate(popups):
            try:
                shots.append(_save_debug_screenshot(p, f"ec_new_tab_{i}"))
            except Exception:
                pass
        tabs = ", ".join((p.url or "(blank)") for p in popups) or "none"
        print(f"[ec] no PDF. new tabs: {tabs}", flush=True)
        if not popups:
            why = "clicking 'Click here' opened no new tab and started no download"
        else:
            why = f"a new tab opened ({tabs}) but it did not contain a PDF"
        raise FetchError(
            f"EC search worked, but {why}. Debug screenshots: {'; '.join(shots)}",
            502,
        )
    finally:
        for target, ev, fn in ((page, "download", on_download),
                               (context, "response", on_response),
                               (context, "page", on_page)):
            try:
                target.remove_listener(ev, fn)
            except Exception:
                pass
        for p in popups:
            try:
                p.close()
            except Exception:
                pass


_AVAIL_RE = re.compile(
    r"Data\s+Availability\s+Period\s+for\s+Village\s+(.+?)\s+(\S.*?)\s+Sub\s*Registrar\s+Office\s*:?\s*"
    r"From\s+(\d{1,2}-[A-Za-z]{3}-\d{4})\s+To\s+(\d{1,2}-[A-Za-z]{3}-\d{4})", re.I | re.S)


def _parse_portal_date(text: str) -> date:
    from datetime import datetime
    return datetime.strptime(text.strip().title(), "%d-%b-%Y").date()


def _read_availability_popup(page):
    """If TNREGINET shows 'Data Availability Period for Village X ... From A To B',
    read the two dates, press Ok, and return (A, B). Otherwise return None."""
    try:
        text = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return None
    m = _AVAIL_RE.search(text)
    if not m:
        return None
    try:
        a, b = _parse_portal_date(m.group(3)), _parse_portal_date(m.group(4))
    except ValueError:
        return None
    print(f"[ec] TNREGINET data for {m.group(1)} ({m.group(2)} SRO): {a} to {b}", flush=True)
    try:
        page.get_by_role("button", name=re.compile(r"^\s*ok\s*$", re.I)).first.click(timeout=3000)
    except Exception:
        try:
            page.get_by_text(re.compile(r"^\s*ok\s*$", re.I)).first.click(timeout=2000)
        except Exception:
            page.keyboard.press("Enter")
    page.wait_for_timeout(600)
    return a, b


def _clamp(start_date: date, end_date: date, avail):
    a, b = avail
    return max(start_date, a), min(end_date, b)


def _wait_not_busy(page, timeout_ms: int = 20000) -> None:
    """TNREGINET covers the page with #fadeBackground / #statusbar while it works."""
    try:
        page.wait_for_function(
            """() => [...document.querySelectorAll('#fadeBackground, #statusbar')]
                     .every(el => el.offsetParent === null || getComputedStyle(el).display === 'none'
                                  || getComputedStyle(el).visibility === 'hidden')""",
            timeout=timeout_ms)
    except Exception:
        pass


def _ensure_dates(page, start_date: date, end_date: date) -> None:
    """Make sure both EC dates are still filled; re-fill any that were cleared.
    If TNREGINET refuses today's date as End Date, fall back to yesterday."""
    from datetime import timedelta
    def shown(sel):
        try:
            return page.locator(sel).input_value(timeout=3000).strip()
        except Exception:
            return ""
    if not shown(START_DATE_INPUT):
        _pick_date(page, START_DATE_INPUT, start_date)
    if not shown(END_DATE_INPUT):
        try:
            _pick_date(page, END_DATE_INPUT, end_date)
        except FetchError:
            _pick_date(page, END_DATE_INPUT, end_date - timedelta(days=1))
    print(f"[ec] dates on form: {shown(START_DATE_INPUT)} -> {shown(END_DATE_INPUT)}", flush=True)


_MARK_RESULT_LINK_JS = """() => {
  document.querySelectorAll('[data-ecdl]').forEach(a => a.removeAttribute('data-ecdl'));
  const links = [...document.querySelectorAll('a')].filter(a =>
      /click\\s*here/i.test(a.innerText || '') && a.offsetParent !== null);
  for (const a of links) {
    const around = ((a.parentElement && a.parentElement.innerText) || '').toLowerCase();
    if (around.includes('availab')) continue;   // "Click Here to know data availability period"
    a.setAttribute('data-ecdl', '1');
    return true;
  }
  return false;
}"""

_POPUP_TEXT_JS = """() => {
  const sel = '.modal.show, .modal.in, [role=dialog], [role=alertdialog], .swal2-popup, .bootbox, .ui-dialog, .alert-danger';
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    if (el.offsetParent === null && getComputedStyle(el).position !== 'fixed') return;
    const t = (el.innerText || '').trim();
    if (t && !/mobile app/i.test(t)) out.push(t.replace(/\\s+/g, ' ').slice(0, 300));
  });
  return out;
}"""


# Plain-text answers TNREGINET prints under the Search button.
_NIL_RE = re.compile(r"no\s+documents?\s+(?:are\s+)?registered[^.\n]*\.?|no\s+records?\s+found[^.\n]*\.?", re.I)
_BAD_CAPTCHA_RE = re.compile(r"[^.\n]*(?:invalid|incorrect|wrong)[^.\n]*(?:captcha|code)[^.\n]*\.?"
                             r"|[^.\n]*(?:captcha|code)[^.\n]*(?:invalid|incorrect|wrong|mismatch)[^.\n]*\.?", re.I)


def _page_answer(page):
    """Return ("nil", text) / ("captcha", text) / (None, "") from the page text."""
    try:
        body = page.locator("body").inner_text(timeout=3000)
    except Exception:
        return None, ""
    m = _NIL_RE.search(body)
    if m:
        return "nil", m.group(0).strip()
    m = _BAD_CAPTCHA_RE.search(body)
    if m:
        return "captcha", m.group(0).strip()
    return None, ""


_NIL_RE = re.compile(r"no\s+documents?\s+registered|no\s+records?\s+found|no\s+data\s+found|nil\s+encumbrance", re.I)
# "Number of Schedules for provided search criteria is more than 200. Please provide the email address
#  and EC pdf will be sent on the same." – TNREGINET won't show such a big EC on screen.
_TOO_MANY_RE = re.compile(r"more\s+than\s+\d+[^.]*|schedules?[^.]*more\s+than|ec\s+pdf\s+will\s+be\s+sent", re.I)
_PORTAL_MSG_RE = re.compile(r"invalid|incorrect|wrong\s+captcha|not\s+available|please\s+(select|enter)|error", re.I)


def _page_lines(page) -> list:
    try:
        text = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return []
    return [" ".join(l.split()) for l in text.splitlines() if 3 < len(l.strip()) < 300]


def submit_captcha(state: dict, sid: str, captcha_text: str) -> dict:
    page = state["page"]
    context = state["context"]

    try:
        _wait_not_busy(page)
        if state.get("ec_dates"):
            try:
                _ensure_dates(page, *state["ec_dates"])
            except Exception as e:
                print(f"[ec] date check skipped: {e}", flush=True)

        alerts = []
        def on_dialog(d):
            alerts.append(d.message)
            try:
                d.accept()
            except Exception:
                pass
        page.on("dialog", on_dialog)

        before_lines = set(_page_lines(page))
        page.locator(CAPTCHA_INPUT).fill(captcha_text)
        page.locator(SEARCH_BUTTON).click()

        # Wait for either the real result link or a message from the portal.
        found, messages = False, []
        deadline = time.time() + 40
        while time.time() < deadline:
            page.wait_for_timeout(700)
            if page.evaluate(_MARK_RESULT_LINK_JS):
                found = True
                break
            kind, text = _page_answer(page)
            if kind == "nil":
                print(f"[ec] TNREGINET: {text}", flush=True)
                try:
                    shot = base64.b64encode(page.screenshot(full_page=True)).decode("utf-8")
                except Exception:
                    shot = ""
                return {"status": "success", "pdf": False, "nil": True,
                        "message": text, "result_text": text, "result_image_base64": shot}
            if kind == "captcha":
                messages = [text]
                break
            too_many = [t for t in alerts + page.evaluate(_POPUP_TEXT_JS) if _TOO_MANY_RE.search(t)]
            if too_many:
                print(f"[ec] TNREGINET: {too_many[0]}", flush=True)
                try:
                    page.remove_listener("dialog", on_dialog)
                except Exception:
                    pass
                try:
                    page.get_by_role("button", name=OK_BUTTON_TEXT).click(timeout=2000)
                except Exception:
                    pass
                return {"status": "too_many", "message": too_many[0]}
            avail = _read_availability_popup(page)
            if avail:
                s0, e0 = state.get("ec_dates") or avail
                if s0 >= avail[0] and e0 <= avail[1]:
                    # Dates are already inside the range: the box was only
                    # information and TNREGINET carries on with the search.
                    continue
                try:
                    page.remove_listener("dialog", on_dialog)
                except Exception:
                    pass
                s1, e1 = _clamp(s0, e0, avail)
                state["ec_dates"] = (s1, e1)
                _wait_not_busy(page)
                try:
                    _pick_date(page, START_DATE_INPUT, s1)
                    _pick_date(page, END_DATE_INPUT, e1)
                except Exception as e:
                    print(f"[ec] could not re-fill dates: {e}", flush=True)
                new_captcha = ""
                try:
                    page.locator(CAPTCHA_INPUT).fill("")
                    cap = page.locator(CAPTCHA_IMAGE)
                    cap.wait_for(state="visible", timeout=8000)
                    new_captcha = base64.b64encode(cap.screenshot()).decode("utf-8")
                except Exception:
                    pass
                return {
                    "status": "retry",
                    "message": (f"TNREGINET has data for this village only from {avail[0]:%d-%b-%Y} "
                                f"to {avail[1]:%d-%b-%Y}. Dates adjusted to {s1:%d-%b-%Y} → {e1:%d-%b-%Y}. "
                                f"Type the new captcha and Submit again."),
                    "captcha_image_base64": new_captcha,
                    "ec_start_date": s1.isoformat(), "ec_end_date": e1.isoformat(),
                }
            # Messages TNREGINET writes on the page itself (not in a popup).
            new_lines = [l for l in _page_lines(page) if l not in before_lines]
            nil = [l for l in new_lines if _NIL_RE.search(l)]
            if nil:
                print(f"[ec] TNREGINET: {nil[0]}", flush=True)
                try:
                    page.remove_listener("dialog", on_dialog)
                except Exception:
                    pass
                shot = ""
                try:
                    shot = base64.b64encode(page.screenshot(full_page=True)).decode("utf-8")
                except Exception:
                    pass
                return {"status": "success", "pdf": False, "nil": True,
                        "message": nil[0], "result_image_base64": shot}
            bad = [l for l in new_lines if _PORTAL_MSG_RE.search(l)]
            popup_texts = page.evaluate(_POPUP_TEXT_JS) + bad
            if alerts or popup_texts:
                messages = alerts + popup_texts
                try:
                    page.get_by_role("button", name=OK_BUTTON_TEXT).click(timeout=2000)
                except PlaywrightTimeoutError:
                    pass
                page.wait_for_timeout(1000)
                if page.evaluate(_MARK_RESULT_LINK_JS):   # message was just "EC ready"
                    found = True
                break
        try:
            page.remove_listener("dialog", on_dialog)
        except Exception:
            pass

        if not found:
            portal_says = " | ".join(dict.fromkeys(messages)) or "no message"
            print(f"[ec] no result after search. URL={page.url} portal says: {portal_says}", flush=True)
            debug_path = _save_debug_screenshot(page, "stuck_after_search")
            new_captcha = ""
            try:
                cap = page.locator(CAPTCHA_IMAGE)
                cap.wait_for(state="visible", timeout=8000)
                new_captcha = base64.b64encode(cap.screenshot()).decode("utf-8")
            except Exception:
                pass
            return {
                "status": "retry" if new_captcha else "error",
                "message": f"TNREGINET says: {portal_says}. (debug screenshot: {debug_path})",
                "captcha_image_base64": new_captcha,
            }

        download_link = page.locator("a[data-ecdl]").first

        # The search worked. Always keep a picture of TNREGINET's result page,
        # so the map can show something even if the PDF can't be captured.
        result_shot = ""
        result_text = ""
        try:
            result_shot = base64.b64encode(page.screenshot(full_page=True)).decode("utf-8")
            result_text = page.locator("body").inner_text(timeout=5000)[:4000]
        except Exception as e:
            print(f"[ec] result screenshot failed: {e}", flush=True)

        pdf_path = os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")
        try:
            how = _grab_ec_pdf(page, context, download_link, pdf_path, wait_s=25)
            print(f"[ec] EC saved ({how}) -> {pdf_path}", flush=True)
        except FetchError as e:
            # Not fatal any more: show the result page instead of a 502.
            print(f"[ec] PDF not captured, showing result page instead: {e.message if hasattr(e, 'message') else e}", flush=True)
            return {
                "status": "success",
                "pdf": False,
                "result_image_base64": result_shot,
                "result_text": result_text,
                "message": "EC search worked on TNREGINET. The PDF could not be captured yet, so this is the result page.",
            }

        try:
            page.get_by_role("button", name=OK_BUTTON_TEXT).click(timeout=4000)
        except PlaywrightTimeoutError:
            pass

        return {"status": "success", "pdf": True, "download_url": f"/api/ec/download/{sid}",
                "result_image_base64": result_shot, "result_text": result_text}
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed while submitting captcha: {e}", 500)


def download_path(sid: str) -> str:
    return os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")