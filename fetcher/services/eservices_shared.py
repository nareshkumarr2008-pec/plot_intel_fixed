"""
Shared District -> Taluk -> Village hierarchy for eservices.tn.gov.in tools.

View Patta/Chitta and FMB Sketch both use the identical #districtCode/
#talukCode/#villageCode fields (confirmed in view_patta_service.py and
fmb_service.py) against the same underlying TN revenue-department master
data, so one harvested hierarchy and one lazy village-fetch implementation
serves both - each tool's service module just wraps these with its own entry
link text, since the village dropdown's live state only exists within the
page session reached via that specific link.
"""

import json
import re
import os
import time

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError

ESERVICES_URL = "https://eservices.tn.gov.in/eservicesnew/index.html"
DISTRICT_SELECT = "#districtCode"
TALUK_SELECT = "#talukCode"
VILLAGE_SELECT = "#villageCode"

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
HIERARCHY_PATH = os.path.join(DATA_DIR, "eservices_tn_hierarchy.json")
VILLAGE_CACHE_DIR = os.path.join(DATA_DIR, "eservices_villages_cache")
os.makedirs(VILLAGE_CACHE_DIR, exist_ok=True)

_hierarchy_cache: dict | None = None

FORM_TIMEOUT_MS = int(os.environ.get("ESERVICES_FORM_TIMEOUT_MS", "45000"))

# eservices.tn.gov.in rate-limits by IP (HTTP 429 "Too Many Requests", confirmed live): once
# limited it serves an error page instead of landform.js, so the dropdowns never fill.
RATE_LIMIT_MSG = ("eservices.tn.gov.in is refusing requests from this internet connection right now "
                  "(HTTP 429 – too many requests). Wait 30–60 minutes and try again.")
_rate_hits: dict[int, int] = {}


BLOCK_TYPES = tuple(t for t in os.environ.get("ESERVICES_BLOCK", "").replace(" ", "").split(",") if t)
_diag: dict = {}


def be_gentle(context, block=None) -> None:
    """Call once per browser context. Counts 429 responses and keeps a short log of
    console errors / failed requests for error messages.
    Nothing is blocked by default any more: Playwright's request interception made the
    page behave differently from your normal Chrome (set ESERVICES_BLOCK=image,font to re-enable)."""
    key = id(context)
    _rate_hits[key] = 0
    log = _diag.setdefault(key, [])

    def _on_response(r):
        if r.status == 429:
            _rate_hits[key] = _rate_hits.get(key, 0) + 1
        if r.status >= 400 and len(log) < 40:
            log.append(f"HTTP {r.status} {r.url.split('?')[0][-70:]}")
    context.on("response", _on_response)
    context.on("requestfailed", lambda rq: len(log) < 40 and log.append(
        f"failed {rq.url.split('?')[0][-70:]} ({rq.failure})"))

    def _watch(page):
        page.on("console", lambda m: m.type == "error" and len(log) < 40 and log.append(f"console: {m.text[:150]}"))
        page.on("pageerror", lambda e: len(log) < 40 and log.append(f"js error: {str(e)[:150]}"))
    for pg in context.pages:
        _watch(pg)
    context.on("page", _watch)

    if BLOCK_TYPES:
        context.route("**/*", lambda route: route.abort()
                      if route.request.resource_type in BLOCK_TYPES else route.continue_())


def diag_summary(page_or_frame, n: int = 4) -> str:
    page = getattr(page_or_frame, "page", None) or page_or_frame
    try:
        log = _diag.get(id(page.context), [])
    except Exception:
        return ""
    return "; ".join(log[-n:])


def rate_limited(page_or_frame) -> bool:
    page = getattr(page_or_frame, "page", None) or page_or_frame       # Frame -> Page
    try:
        return _rate_hits.get(id(page.context), 0) > 0
    except Exception:
        return False
DEBUG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "debug")


def save_debug(pages, tag: str) -> str:
    """Screenshot + HTML of every open tab, so a failure can be diagnosed later."""
    os.makedirs(DEBUG_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    saved = []
    for i, p in enumerate(pages):
        base = os.path.join(DEBUG_DIR, f"{tag}_{stamp}_tab{i}")
        try:
            p.screenshot(path=base + ".png", full_page=True)
            with open(base + ".html", "w", encoding="utf-8") as f:
                f.write(p.content())
            saved.append(base + ".png")
        except Exception:
            pass
    return ", ".join(saved) or "(no screenshot)"


def open_form(context, page, link_text: str, allow_frame: bool = False):
    """Click an eservices.tn.gov.in entry link and return where the #districtCode form is.

    Handles the three ways the portal has been seen to behave:
      - form opens in the SAME tab            -> returns that page
      - link opens a NEW tab (target=_blank)  -> returns the new page
      - form sits inside an <iframe>          -> returns the frame (only if allow_frame)
    On failure raises FetchError naming the debug screenshot."""
    link = page.get_by_role("link", name=link_text).first
    try:
        link.wait_for(state="visible", timeout=FORM_TIMEOUT_MS)
    except PlaywrightTimeoutError:
        raise FetchError(f"eservices.tn.gov.in loaded but the link '{link_text}' wasn't found "
                         f"(site changed or down?). Debug: {save_debug(context.pages, 'eservices_nolink')}", 502)
    before = len(context.pages)
    link.click()
    deadline = time.time() + FORM_TIMEOUT_MS / 1000
    while time.time() < deadline:
        pages = list(context.pages)
        candidates = pages[before:][::-1] + [page] if len(pages) > before else [page]   # newest tab first
        for p in candidates:
            try:
                if p.locator(DISTRICT_SELECT).count():
                    p.locator(DISTRICT_SELECT).wait_for(state="attached", timeout=5000)
                    return p
                if allow_frame:
                    for fr in p.frames:
                        if fr is not p.main_frame and fr.locator(DISTRICT_SELECT).count():
                            return fr
            except Exception:
                continue
        time.sleep(0.5)
    raise FetchError(f"The eservices form (#districtCode) did not appear after clicking '{link_text}' "
                     f"(site slow/down, or its layout changed). Debug: {save_debug(context.pages, 'eservices_noform')}", 502)


def get_hierarchy() -> dict:
    global _hierarchy_cache
    if _hierarchy_cache is None:
        with open(HIERARCHY_PATH, "r", encoding="utf-8") as f:
            _hierarchy_cache = json.load(f)
    return _hierarchy_cache


def _wait_for_cascade(page, select_locator, previous_count: int, timeout_ms: int = 15000) -> None:
    page.wait_for_function(
        """([el, prev]) => el.options.length !== prev""",
        arg=[select_locator.element_handle(), previous_count],
        timeout=timeout_ms,
    )


def _village_cache_path(district_value: str, taluk_value: str) -> str:
    key = f"{district_value}_{taluk_value}".replace(":", "-").replace("/", "-").replace(" ", "_")
    return os.path.join(VILLAGE_CACHE_DIR, f"{key}.json")


OPTIONS_TIMEOUT_MS = int(os.environ.get("ESERVICES_OPTIONS_TIMEOUT_MS", "60000"))


def _options(select_locator) -> list[tuple[str, str]]:
    return [((o.get_attribute("value") or "").strip(), o.inner_text().strip())
            for o in select_locator.locator("option").all()]


_COUNT_JS = """(el) => Array.from(el.options).filter(o => o.value && o.value !== '0' && !/select/i.test(o.text)).length"""


def wait_for_options(page, select_locator, what: str, timeout_ms: int = OPTIONS_TIMEOUT_MS) -> None:
    """Wait until the dropdown has real options. Like a person would, it also clicks
    the dropdown open now and then (some pages fill a list only when it is opened),
    and reloads the form once if the district list stays empty."""
    start = time.time()
    reloaded = False
    last_nudge = 0.0
    while (time.time() - start) * 1000 < timeout_ms:
        try:
            if select_locator.evaluate(_COUNT_JS) > 0:
                if (time.time() - start) > 1:
                    print(f"[eservices] {what} list ready after {time.time() - start:.1f}s", flush=True)
                return
        except Exception:
            pass
        if rate_limited(page):
            raise FetchError(RATE_LIMIT_MSG, 503)
        now = time.time()
        if now - last_nudge > 5:
            last_nudge = now
            try:   # open the dropdown and close it again
                select_locator.click(timeout=2000)
                page.keyboard.press("Escape")
            except Exception:
                pass
        if what == "district" and not reloaded and now - start > 25:
            reloaded = True
            print("[eservices] district list still empty after 25s - reloading the form once", flush=True)
            try:
                page.reload(timeout=60000)
            except Exception:
                pass
        page.wait_for_timeout(700)

    pages = []
    try:
        pages = page.page.context.pages if hasattr(page, "page") else page.context.pages
    except Exception:
        pass
    shot = save_debug(pages, f"no_{what}_list")
    seen = diag_summary(page)
    print(f"[eservices] {what} list empty. browser log: {seen or 'nothing unusual'}", flush=True)
    raise FetchError(f"eservices.tn.gov.in didn't fill the {what} list within {timeout_ms // 1000}s. "
                     f"Browser saw: {seen or 'no errors'}. Debug: {shot}", 504)


def _name_key(s: str) -> str:
    s = re.sub(r"[^a-z]", "", (s or "").lower()).replace("y", "i")
    return re.sub(r"(.)\1+", r"\1", s)


CHANNEL = os.environ.get("PLAYWRIGHT_CHANNEL", "chrome").strip()   # "chrome" = your installed Google Chrome


def launch_browser(pw, headless: bool):
    """Use the installed Google Chrome if present (it loads eservices fine for you);
    otherwise Playwright's bundled Chromium."""
    if CHANNEL and CHANNEL.lower() not in ("chromium", "none"):
        try:
            b = pw.chromium.launch(channel=CHANNEL, headless=headless, slow_mo=200)
            print(f"[eservices] browser: installed {CHANNEL}", flush=True)
            return b
        except Exception as e:
            print(f"[eservices] {CHANNEL} not available ({str(e).splitlines()[0]}); using Playwright Chromium", flush=True)
    return pw.chromium.launch(headless=headless, slow_mo=200)


def send_otp(page, mobile_no: str) -> None:
    """Type the mobile number on the already-filled eservices form and press Get OTP."""
    if not re.fullmatch(r"\d{10}", mobile_no or ""):
        raise FetchError("Enter a 10-digit mobile number.", 400)
    box = page.get_by_role("textbox", name=re.compile(r"Mobile", re.I))
    if not box.count():
        box = page.locator("input[placeholder*='Mobile' i], input[name*='mobile' i]")
    box.first.fill(mobile_no)
    page.get_by_role("button", name=re.compile(r"Get\s*OTP", re.I)).first.click()
    print("[eservices] Get OTP clicked", flush=True)


def fill_location(page, payload: dict) -> None:
    """Open the real dropdowns on the eservices form and pick district, taluk and
    village - by the revenue code the map already knows, else by name.
    No separate village-list fetch is needed."""
    picks = (("#districtCode", "district_code", "district", "district"),
             ("#talukCode", "taluk_code", "taluk", "taluk"),
             ("#villageCode", "village_code", "village", "village"))
    # wait_for_options clicks the lists open and reloads the form once if districts stay empty.
    for sel, code_key, label_key, what in picks:
        loc = page.locator(sel)
        wait_for_options(page, loc, what)
        choose_option(loc, str(payload.get(code_key) or ""), payload.get(label_key) or "", what)
        print(f"[eservices] {what}: picked {loc.input_value()!r} for "
              f"{payload.get(label_key)!r} ({payload.get(code_key)})", flush=True)


def choose_option(select_locator, value: str, label: str, what: str) -> None:
    """Select by the harvested value; fall back to '14' ~ '14/Y' style variants, then to the label."""
    opts = _options(select_locator)
    values = [v for v, _ in opts]
    if value in values:
        select_locator.select_option(value=value); return
    base = value.split("/")[0]
    for v in values:
        if v and v.split("/")[0] == base:
            select_locator.select_option(value=v); return
    if label:
        for v, t in opts:
            if v and t.strip().lower() == label.strip().lower():
                select_locator.select_option(value=v); return
        for v, t in opts:
            if v and label.strip().lower() in t.strip().lower():
                select_locator.select_option(value=v); return
    if label:   # spelling differs between TNGIS and eservices (Vilathuppatti / Vilathuppatty)
        import difflib
        keys = {_name_key(t): v for v, t in opts if v}
        hit = difflib.get_close_matches(_name_key(label), list(keys), n=1, cutoff=0.8)
        if hit:
            select_locator.select_option(value=keys[hit[0]]); return
    sample = ", ".join(f"{v}={t}" for v, t in opts[:8])
    raise FetchError(f"{what} '{label or value}' (code {value}) is not in the portal's list now. "
                     f"Portal shows: {sample} …", 400)


DIRECT_AJAX = os.environ.get("ESERVICES_DIRECT", "true").strip().lower() not in ("false", "0", "no")


def get_villages(link_text: str, district_value: str, taluk_value: str) -> list[dict]:
    cache_path = _village_cache_path(district_value, taluk_value)
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    # 1) Direct: the same small ajax call the page itself makes (3 requests, no browser).
    if DIRECT_AJAX:
        from services import eservices_ajax
        try:
            villages = eservices_ajax.get_villages(district_value, taluk_value)
            print(f"[eservices] villages {district_value}/{taluk_value}: {len(villages)} (direct)")
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(villages, f, ensure_ascii=False)
            return villages
        except FetchError as e:
            if e.status_code == 503:                 # rate-limited: a browser would only make it worse
                raise
            print(f"[eservices] direct village load failed ({e}); trying the browser")

    # 2) Fallback: drive the form in a browser.
    return _get_villages_browser(link_text, district_value, taluk_value, cache_path)


def _get_villages_browser(link_text: str, district_value: str, taluk_value: str, cache_path: str) -> list[dict]:

    h = get_hierarchy().get(district_value, {})
    district_label = h.get("label", "")
    taluk_label = h.get("taluks", {}).get(taluk_value, {}).get("label", "")

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=PLAYWRIGHT_HEADLESS)
            # eservices.tn.gov.in's TLS certificate is currently outside its
            # valid date range (ERR_CERT_DATE_INVALID) - confirmed live.
            context = browser.new_context(ignore_https_errors=ESERVICES_IGNORE_TLS)
            be_gentle(context)
            page = context.new_page()
            try:
                page.goto(ESERVICES_URL, timeout=60000)
                page = open_form(context, page, link_text, allow_frame=True)   # page, new tab or frame

                district_select = page.locator(DISTRICT_SELECT)
                taluk_select = page.locator(TALUK_SELECT)
                village_select = page.locator(VILLAGE_SELECT)

                wait_for_options(page, district_select, "district")
                choose_option(district_select, district_value, district_label, "District")
                wait_for_options(page, taluk_select, "taluk")
                choose_option(taluk_select, taluk_value, taluk_label, "Taluk")
                wait_for_options(page, village_select, "village")
                page.wait_for_timeout(800)          # let the list finish filling

                villages = [
                    {"value": v, "label": t} for v, t in _options(village_select)
                    if v and "select" not in t.lower()
                ]
            except (FetchError, PlaywrightTimeoutError) as e:
                shot = save_debug(context.pages, "eservices_villages")
                if isinstance(e, FetchError):
                    raise FetchError(f"{e} · Debug: {shot}", e.status_code)
                raise FetchError(f"Failed to fetch villages (portal too slow?): {str(e).splitlines()[0]} · Debug: {shot}", 504)
            finally:
                browser.close()
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed to fetch villages: {e}", 502)

    if not villages:
        raise FetchError("The portal returned an empty village list. Try again.", 502)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(villages, f, ensure_ascii=False)
    return villages