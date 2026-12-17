"""TSLR extract (Town Survey Land Register) retrieval via Selenium WebDriver (headless Chrome).

Navigates the official Tamil Nadu e-Services portal (https://eservices.tn.gov.in/) through Citizen Services
without bypassing OTP, CAPTCHA, or portal access controls. Preserves only genuine government PDFs when
supplied by the portal (never generating replacement PDFs via printToPDF or HTML-to-PDF).
"""
import base64
import difflib
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import time
import traceback
from urllib.parse import urlsplit

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    JavascriptException,
    NoAlertPresentException,
    NoSuchElementException,
    NoSuchWindowException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from core.browser import chromium_launch_args
from core.config import (
    BROWSER_UA,
    ESERVICES_IGNORE_TLS,
    SELENIUM_HEADLESS,
    TSLR_CAPTCHA_RELAY_AUTHORIZED,
    TSLR_GOV_AUTH_REF,
)
from core.errors import FetchError
from services import a_register_service, uploads, view_patta_service
from services.eservices_shared.constants import (
    DEBUG_DIR,
    ESERVICES_URL,
    FORM_TIMEOUT_MS,
    OPTIONS_TIMEOUT_MS,
    RATE_LIMIT_MSG,
)
from services.eservices_shared.name_key import _name_key
from services.eservices_shared.otp_patterns import OTP_LIMIT_RE, OTP_OK_RE, TIMER_RE
from services.html_table import parse_html_table

log = logging.getLogger("tslr.selenium")

TSLR_LINK_TEXT = "TSLR Extract"
NO_PDF_MSG = "Original government PDF is not available from the portal response."
TSLR_DOWNLOAD_DIR = Path(__file__).resolve().parent.parent / "downloads" / "tslr"
FORM_TIMEOUT_S = max(20, FORM_TIMEOUT_MS // 1000)
OPTIONS_TIMEOUT_S = max(20, OPTIONS_TIMEOUT_MS // 1000)
OTP_WAIT_S = 15
RESULT_WAIT_S = 30

# (payload key, CSS selector, display label, code key for district/taluk)
CHAIN = (
    ("district", "#district", "District", "district_code"),
    ("taluk", "#taluk", "Taluk", "taluk_code"),
    ("town", "#village", "Town", ""),
    ("ward_no", "#wardno", "Ward", ""),
    ("block_no", "#blockno", "Block", ""),
    ("survey_no", "#surveyno_urb", "Town survey number", ""),
    ("subdiv_no", "#subdvnno_urb", "Sub-division", ""),
)
CHAIN_MAP = {k: (sel, what, code_key) for k, sel, what, code_key in CHAIN}

_NAV_IGNORED = (
    NoSuchElementException,
    StaleElementReferenceException,
    JavascriptException,
    NoSuchWindowException,
)
_ACCESS_DENIED_RE = re.compile(r"\b(403\s*forbidden|access\s+denied)\b", re.I)
_RATE_LIMIT_RE = re.compile(r"\b(429|too\s+many\s+requests)\b", re.I)
_PORTAL_ERR_RE = re.compile(r"url\s+(which\s+does\s+not\s+exist|does\s+not\s+match)", re.I)
_NET_UNAVAIL_RE = re.compile(
    r"ERR_NAME_NOT_RESOLVED|ERR_CONNECTION_REFUSED|ERR_CONNECTION_TIMED_OUT|"
    r"ERR_INTERNET_DISCONNECTED|ERR_TUNNEL_CONNECTION_FAILED|ERR_CONNECTION_RESET",
    re.I,
)
_EXPIRED_OTP_RE = re.compile(r"expir|time\s*out", re.I)
_OTP_VERIFY_OK_RE = re.compile(r"verified|success", re.I)
_CAPTCHA_WRONG_RE = re.compile(r"captcha|authentication\s+value|valid\s+code|கேப்ட்சா|அங்கீகார|குறியீ", re.I)
_REDACT_RE = re.compile(
    r"(xsrf[-_]?token|cookie|authorization|bearer|otp_no|mobileno|mobile_no|ono|otp|jsessionid|action_id|token|captentr|captcha|identifier)\s*[:=]\s*[^\s,;\"']+",
    re.I,
)
_PHONE_RE = re.compile(r"\b[6-9]\d{9}\b")
_THIRD_PARTY_CAPTCHA_SELECTORS = (
    "iframe[src*='recaptcha' i]",
    ".g-recaptcha",
    "iframe[src*='hcaptcha' i]",
    ".h-captcha",
    "iframe[src*='challenges.cloudflare.com' i]",
    ".cf-turnstile",
    "#cf-chl-widget",
)
_FIRST_PARTY_CAPTCHA_SELECTORS = (
    "#captcha_part",
    "#captEntr",
    "#captcha_name",
    "input[name*='capt' i]",
    "img[src*='captcha' i]",
)
_CAPTCHA_SELECTORS = _THIRD_PARTY_CAPTCHA_SELECTORS + _FIRST_PARTY_CAPTCHA_SELECTORS


def _scrub(text: str) -> str:
    raw = text if isinstance(text, str) else str(text or "")
    cleaned = _REDACT_RE.sub(r"\1=[REDACTED]", raw)
    return _PHONE_RE.sub("[PHONE]", cleaned)


def _sanitize_url(url: str) -> str:
    """Keep scheme, host, and path for diagnostics while dropping any query tokens."""
    if not url:
        return ""
    if url.startswith(("blob:", "data:")):
        return url.split(",", 1)[0][:80]
    try:
        parts = urlsplit(url)
        if not parts.scheme or not parts.netloc:
            return url.split("?", 1)[0][:160]
        return f"{parts.scheme}://{parts.netloc}{parts.path}"
    except Exception:
        return url.split("?", 1)[0][:160]


def _diag(state: dict) -> dict:
    """Return the mutable per-session structured diagnostics dict."""
    return state.setdefault("diagnostics", {})


def diag_path(sid: str) -> Path:
    """Path to the persisted non-sensitive diagnostics JSON for a TSLR session."""
    safe_sid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(sid or "unknown"))
    return Path(DEBUG_DIR) / f"tslr_diag_{safe_sid}.json"


def _write_session_diag(state: dict, sid: str | None = None) -> Path | None:
    """Persist per-session structured diagnostics JSON in backend/fetcher/debug/."""
    sess_id = str(sid or state.get("session_id") or "").strip()
    if not sess_id:
        return None
    out = diag_path(sess_id)
    payload = {
        "session_id": sess_id,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine": "selenium",
        "step": state.get("step", "unknown"),
        "stage": state.get("stage", "unknown"),
        "otp_sent": bool(state.get("otp_sent", False)),
        "otp_verified": bool(state.get("otp_verified", False)),
        "pdf_available": bool(state.get("pdf_available", False)),
        "pdf_sha256": state.get("pdf_sha256"),
        "pdf_source": state.get("pdf_source"),
        "pdf_message": state.get("pdf_message"),
        "picked": state.get("picked", {}),
        "diagnostics": state.get("diagnostics", {}),
    }
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return out
    except Exception:
        return None


def load_session_diag(sid: str) -> dict | None:
    """Read persisted non-sensitive diagnostics for a completed/closed TSLR session."""
    p = diag_path(sid)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save_debug(driver, tag: str, stage: str = "", exc: Exception | None = None) -> str:
    """Save screenshot, HTML, and structured non-sensitive diagnostics in backend/fetcher/debug/."""
    os.makedirs(DEBUG_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = os.path.join(DEBUG_DIR, f"{tag}_{stamp}")
    saved = []
    try:
        driver.save_screenshot(base + ".png")
        saved.append(base + ".png")
    except Exception:
        pass
    try:
        with open(base + ".html", "w", encoding="utf-8") as f:
            f.write(_scrub(driver.page_source or ""))
    except Exception:
        pass

    diag: dict = {"timestamp": stamp, "stage": stage}
    try:
        diag["url"] = driver.current_url
    except Exception:
        diag["url"] = ""
    try:
        diag["title"] = driver.title
    except Exception:
        diag["title"] = ""
    try:
        diag["ready_state"] = driver.execute_script("return document.readyState")
    except Exception:
        diag["ready_state"] = ""
    try:
        diag["window_handles"] = len(driver.window_handles)
    except Exception:
        diag["window_handles"] = 0
    diag["visible_text"] = _scrub(_body_text(driver)[:1500])

    console_errs = []
    try:
        for entry in driver.get_log("browser"):
            if entry.get("level") in ("SEVERE", "WARNING"):
                console_errs.append(f"{entry.get('level')}: {_scrub(str(entry.get('message', ''))[:240])}")
    except Exception:
        pass
    diag["console_errors"] = console_errs[:20]
    if exc is not None:
        diag["exception"] = _scrub(f"{type(exc).__name__}: {getattr(exc, 'msg', None) or exc}")

    try:
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump(diag, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    return saved[0] if saved else base + ".json"


def _session_download_dir(state: dict) -> Path:
    """Create and return an isolated download directory for a single TSLR session."""
    sess_key = str(state.get("session_id") or secrets.token_hex(6)).strip()
    dl_dir = TSLR_DOWNLOAD_DIR / f"sess_{sess_key}"
    dl_dir.mkdir(parents=True, exist_ok=True)
    return dl_dir


def _cleanup_download_dir(state: dict) -> None:
    """Remove a session's temporary download directory, tolerating an already-missing path."""
    dl_dir = state.get("dl_dir")
    if not dl_dir:
        return
    dl_path = Path(dl_dir)
    if not dl_path.exists():
        return
    try:
        shutil.rmtree(dl_path)
    except FileNotFoundError:
        pass


def _create_driver(download_dir: str) -> webdriver.Chrome:
    """Start an isolated headless Google Chrome WebDriver without stealth or fingerprint spoofing."""
    if not download_dir:
        raise FetchError("TSLR session download directory is not configured.", 500, "internal_error")
    dl_path = Path(download_dir).resolve()
    if not dl_path.is_dir():
        raise FetchError(f"TSLR session download directory does not exist: {dl_path}", 500, "internal_error")
    resolved_dl_dir = str(dl_path)

    opts = webdriver.ChromeOptions()
    if SELENIUM_HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1366,900")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument(f"--user-agent={BROWSER_UA}")
    for arg in chromium_launch_args("eservices.tn.gov.in"):
        opts.add_argument(arg)
    if ESERVICES_IGNORE_TLS:
        opts.add_argument("--ignore-certificate-errors")
    opts.page_load_strategy = "eager"
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL", "performance": "ALL"})
    opts.add_experimental_option(
        "prefs",
        {
            "download.default_directory": resolved_dl_dir,
            "download.prompt_for_download": False,
            "plugins.always_open_pdf_externally": True,
        },
    )
    try:
        driver = webdriver.Chrome(options=opts)
        driver.set_page_load_timeout(60)
        try:
            driver.execute_cdp_cmd("Page.setDownloadBehavior", {"behavior": "allow", "downloadPath": resolved_dl_dir})
        except Exception:
            pass
        return driver
    except WebDriverException as e:
        raise FetchError(
            f"Could not start headless Chrome via Selenium: {e.msg or e}",
            500,
            "internal_error",
        )


def _body_text(driver) -> str:
    try:
        txt = driver.find_element(By.TAG_NAME, "body").text
        return txt.strip() if isinstance(txt, str) else ""
    except Exception:
        return ""


def _check_portal_restrictions(driver, stage: str = "") -> None:
    """Stop immediately if the portal returned an access denial, rate limit, or invalid URL page."""
    try:
        url = (driver.current_url or "").lower()
    except Exception:
        url = ""
    if "error.jsp" in url:
        shot = _save_debug(driver, "tslr_sel_error_jsp", stage=stage)
        raise FetchError(
            f"eservices.tn.gov.in redirected to an error page ({driver.current_url}). Debug: {shot}",
            502,
            "navigation_failed",
        )

    body = _body_text(driver)
    if _RATE_LIMIT_RE.search(body):
        raise FetchError(RATE_LIMIT_MSG, 503, "rate_limited")
    if _ACCESS_DENIED_RE.search(body):
        shot = _save_debug(driver, "tslr_sel_denied", stage=stage)
        raise FetchError(
            f"eservices.tn.gov.in denied access ({body.splitlines()[0][:140]}). Debug: {shot}",
            403,
            "portal_access_denied",
        )
    if _PORTAL_ERR_RE.search(body):
        shot = _save_debug(driver, "tslr_sel_url_err", stage=stage)
        raise FetchError(
            f"eservices.tn.gov.in rejected the navigation URL: {body.splitlines()[0][:160]}. Debug: {shot}",
            502,
            "navigation_failed",
        )


def _is_captcha_relay_authorized() -> bool:
    """True when TSLR_CAPTCHA_RELAY_AUTHORIZED is enabled to display first-party portal CAPTCHAs in-app."""
    return bool(TSLR_CAPTCHA_RELAY_AUTHORIZED)


def _any_visible(driver, selectors: tuple[str, ...]) -> bool:
    for sel in selectors:
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                if el.is_displayed():
                    return True
        except Exception:
            continue
    return False


def _third_party_captcha_visible(driver) -> bool:
    return _any_visible(driver, _THIRD_PARTY_CAPTCHA_SELECTORS)


def _first_party_captcha_visible(driver) -> bool:
    return _any_visible(driver, _FIRST_PARTY_CAPTCHA_SELECTORS)


def _captcha_visible(driver) -> bool:
    """True when any visible CAPTCHA element is rendered on the active page."""
    return _third_party_captcha_visible(driver) or _first_party_captcha_visible(driver)


def _find_captcha_img_element(driver):
    for sel in ("#captcha_name", "#captcha_part img", "img[src*='captcha' i]"):
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                if el.is_displayed():
                    return el
        except Exception:
            continue
    return None


def _read_captcha_img_src(driver) -> str:
    el = _find_captcha_img_element(driver)
    if el is None:
        return ""
    try:
        return (el.get_attribute("src") or "").strip()
    except Exception:
        return ""


def _wait_and_extract_captcha_image(driver, timeout_s: float = 5.0) -> str:
    """Extract the genuine portal CAPTCHA PNG from the authenticated Selenium DOM (never synthetic)."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        el = _find_captcha_img_element(driver)
        if el is not None:
            try:
                src = (el.get_attribute("src") or "").strip()
                ready = bool(
                    driver.execute_script(
                        "var i=arguments[0]; return Boolean(i && i.complete && i.naturalWidth > 0);", el
                    )
                )
            except Exception:
                src, ready = "", False
            if src.startswith("data:image/") and len(src) > 64:
                return src
            if ready:
                png = el.screenshot_as_png
                if png and png.startswith(b"\x89PNG"):
                    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")
        time.sleep(0.2)
    raise FetchError(
        "eservices.tn.gov.in requested CAPTCHA verification, but its image did not finish loading.",
        502,
        "captcha_required",
    )


def _find_captcha_input(driver):
    for sel in ("#captEntr", "#captcha_part input[type='text']", "input[name*='capt' i]"):
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                if el.is_displayed() and el.is_enabled():
                    return el
        except Exception:
            continue
    return None


def _raise_captcha(driver, state: dict) -> None:
    """Stop automation immediately when CAPTCHA appears without authorised relay."""
    stage = state.get("stage", "captcha")
    log.warning("[tslr-sel] CAPTCHA detected at stage=%s; stopping automation", stage)
    state["step"] = "captcha_required"
    _save_debug(driver, "tslr_sel_captcha", stage=stage)
    raise FetchError(
        "eservices.tn.gov.in is requesting a CAPTCHA verification. Written government authorisation "
        "is required before enabling in-app CAPTCHA relay.",
        422,
        "captcha_required",
    )


def _dismiss_alert(driver) -> str:
    """Read and dismiss a native browser alert or visible SweetAlert2 popup; '' when none."""
    try:
        alert = driver.switch_to.alert
        text = (alert.text or "").strip()
        alert.accept()
        return text
    except NoAlertPresentException:
        pass
    except Exception:
        pass

    try:
        popups = [p for p in driver.find_elements(By.CSS_SELECTOR, ".swal2-popup") if p.is_displayed()]
        if not popups:
            return ""
        popup = popups[0]
        text = ""
        for sel in (".swal2-html-container", ".swal2-title"):
            parts = popup.find_elements(By.CSS_SELECTOR, sel)
            if parts:
                text = (parts[0].text or "").strip()
                if text:
                    break
        btns = [b for b in popup.find_elements(By.CSS_SELECTOR, ".swal2-confirm") if b.is_displayed()]
        if btns:
            btns[0].click()
            try:
                WebDriverWait(driver, 4).until(
                    lambda d: not any(p.is_displayed() for p in d.find_elements(By.CSS_SELECTOR, ".swal2-popup"))
                )
            except TimeoutException:
                pass
        return text
    except Exception:
        return ""


_INVALID_OPTION_TOKENS = frozenset({"undefined", "null", "none", "nan"})


def _read_options(driver, sel: str, *, include_invalid: bool = False) -> list[dict]:
    """Read non-placeholder <option> items from a <select> safely."""
    try:
        el = driver.find_element(By.CSS_SELECTOR, sel)
        opts = []
        for o in el.find_elements(By.TAG_NAME, "option"):
            v = (o.get_attribute("value") or "").strip()
            t = (o.text or "").strip()
            if not v or v == "0" or re.search(r"select", t, re.I):
                continue
            if not include_invalid and (v.lower() in _INVALID_OPTION_TOKENS or t.lower() in _INVALID_OPTION_TOKENS):
                continue
            opts.append({"value": v, "label": t})
        return opts
    except StaleElementReferenceException:
        return []


def _wait_for_options(driver, sel: str, what: str, stage: str) -> list[dict]:
    """Explicitly wait until a dependent dropdown is populated."""
    started = time.time()
    deadline = started + OPTIONS_TIMEOUT_S
    while time.time() < deadline:
        _check_portal_restrictions(driver, stage)
        alert = _dismiss_alert(driver)
        if alert:
            raise FetchError(f"eservices.tn.gov.in says: {alert}", 400, "navigation_failed")
        opts = _read_options(driver, sel)
        if opts:
            return opts
        if time.time() - started >= 3.0:
            raw_opts = _read_options(driver, sel, include_invalid=True)
            if raw_opts and all(
                o["value"].lower() in _INVALID_OPTION_TOKENS or o["label"].lower() in _INVALID_OPTION_TOKENS
                for o in raw_opts
            ):
                shot = _save_debug(driver, f"tslr_sel_undefined_{what.replace(' ', '_')}", stage=stage)
                log.warning("[tslr-sel] %s only had portal placeholder %r (debug: %s)", what, raw_opts, shot)
                raise FetchError(
                    f"eservices.tn.gov.in has no {what} / TSLR records listed for this selection "
                    f"(the portal returned 'undefined'). Try another Ward or Town, or use Rural Patta / Chitta for village land.",
                    400,
                    "no_tslr_data",
                )
        time.sleep(0.25)
    shot = _save_debug(driver, f"tslr_sel_no_{what.replace(' ', '_')}", stage=stage)
    log.warning("[tslr-sel] %s did not populate within %ds (debug: %s)", what, OPTIONS_TIMEOUT_S, shot)
    raise FetchError(
        f"eservices.tn.gov.in did not populate the {what} list within {OPTIONS_TIMEOUT_S} s. "
        f"This ward or block may have no Town Survey (TSLR) records on the portal.",
        504,
        "portal_timeout",
    )


def _same_base(a: str, b: str) -> bool:
    return a.split("/")[0].lstrip("0") == b.split("/")[0].lstrip("0")


def _match_option(opts: list[dict], code: str, label: str, key: str) -> str | None:
    """Find the matching <option value> for code/label without ever picking a blank placeholder."""
    values = [o["value"] for o in opts]
    if code and code in values:
        return code
    if code and code.split("/")[0].lstrip("0"):
        hit = next((v for v in values if _same_base(v, code)), None)
        if hit:
            return hit

    want = (label or "").strip().lower()
    if want:
        if want in values:
            return want
        exact = next((o["value"] for o in opts if o["label"].strip().lower() == want), None)
        if exact:
            return exact
        partial = next((o["value"] for o in opts if want in o["label"].strip().lower()), None)
        if partial:
            return partial
        keys = {_name_key(o["label"]): o["value"] for o in opts}
        close = difflib.get_close_matches(_name_key(label), list(keys), n=1, cutoff=0.8)
        if close:
            return keys[close[0]]
        if key == "subdiv_no" and want == "-":
            zero = next((o["value"] for o in opts if o["label"].strip() in ("-", "0")), None)
            if zero:
                return zero
            if len(opts) == 1:
                return opts[0]["value"]
    return None


def _select_by_value(driver, sel: str, value: str) -> str:
    """Select an option cleanly using Selenium Select, retrying once on stale DOM rebuild."""
    for attempt in range(2):
        try:
            el = driver.find_element(By.CSS_SELECTOR, sel)
            Select(el).select_by_value(value)
            return (driver.find_element(By.CSS_SELECTOR, sel).get_attribute("value") or "").strip()
        except StaleElementReferenceException:
            if attempt == 1:
                raise
            time.sleep(0.15)
    return ""


def _instant_scroll_and_click(driver, locator) -> None:
    """Scroll the element into view instantly (avoiding CSS smooth-scroll race) and click once."""
    el = WebDriverWait(driver, 15, ignored_exceptions=_NAV_IGNORED).until(EC.element_to_be_clickable(locator))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});", el)
    try:
        el.click()
    except (ElementClickInterceptedException, StaleElementReferenceException):
        el = WebDriverWait(driver, 10, ignored_exceptions=_NAV_IGNORED).until(EC.element_to_be_clickable(locator))
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});", el
        )
        try:
            el.click()
        except ElementClickInterceptedException:
            driver.execute_script("arguments[0].click();", el)


def _open_tslr_form(driver, state: dict) -> None:
    """Navigate from https://eservices.tn.gov.in/ through Citizen Services to TSLR Extract."""
    state["stage"] = "open_portal"
    try:
        driver.get(ESERVICES_URL)
    except TimeoutException as e:
        shot = _save_debug(driver, "tslr_sel_portal_timeout", stage="open_portal", exc=e)
        raise FetchError(f"eservices.tn.gov.in timed out while loading Citizen Services. Debug: {shot}", 504, "portal_timeout")
    except WebDriverException as e:
        msg = str(getattr(e, "msg", None) or e)
        shot = _save_debug(driver, "tslr_sel_portal_err", stage="open_portal", exc=e)
        if _NET_UNAVAIL_RE.search(msg):
            raise FetchError(f"eservices.tn.gov.in is currently unreachable ({msg.splitlines()[0]}). Debug: {shot}", 503, "portal_unavailable")
        raise FetchError(f"Failed to load eservices.tn.gov.in: {msg.splitlines()[0]}. Debug: {shot}", 502, "navigation_failed")

    _check_portal_restrictions(driver, "open_portal")

    wait = WebDriverWait(driver, FORM_TIMEOUT_S, poll_frequency=0.35, ignored_exceptions=_NAV_IGNORED)

    def _landing_ready(d) -> bool:
        _check_portal_restrictions(d, "open_portal")
        has_ctl = bool(d.find_elements(By.ID, "chooseEnglish")) or bool(
            d.find_elements(By.CSS_SELECTOR, "a[onclick*='openMenu(6)']")
        )
        if not has_ctl:
            return False
        return bool(d.execute_script("return typeof openMenu === 'function' && typeof getLangMode === 'function';"))

    wait.until(_landing_ready)

    state["stage"] = "select_english"
    eng_btns = [b for b in driver.find_elements(By.ID, "chooseEnglish") if b.is_displayed()]
    if eng_btns:
        _instant_scroll_and_click(driver, (By.ID, "chooseEnglish"))
        try:
            WebDriverWait(driver, 8).until(EC.invisibility_of_element_located((By.ID, "langWelcomeOverlay")))
        except TimeoutException:
            pass

    state["stage"] = "click_tslr_menu"
    tslr_locator = (By.XPATH, "//a[contains(@onclick,'openMenu(6)') or contains(normalize-space(.), 'TSLR Extract')]")
    before_handles = list(driver.window_handles)
    before_url = driver.current_url or ""
    _instant_scroll_and_click(driver, tslr_locator)
    clicked_at = time.time()
    retried_click = False

    state["stage"] = "wait_view_chitta"

    def _form_ready(d) -> bool:
        nonlocal retried_click
        new_handles = [h for h in d.window_handles if h not in before_handles]
        if new_handles and d.current_window_handle != new_handles[-1]:
            d.switch_to.window(new_handles[-1])

        _check_portal_restrictions(d, "wait_view_chitta")
        alert = _dismiss_alert(d)
        if alert:
            raise FetchError(f"eservices.tn.gov.in could not open TSLR Extract: {alert}", 502, "navigation_failed")
        if _captcha_visible(d):
            _raise_captcha(d, state)

        if not retried_click and (time.time() - clicked_at) > 8 and (d.current_url or "") == before_url:
            menu_fired = d.execute_script(
                "return performance.getEntriesByType('resource').some(function(r){ return r.name.indexOf('api/menu/open') !== -1; });"
            )
            if not menu_fired:
                retried_click = True
                log.warning("[tslr-sel] api/menu/open did not fire after initial click; retrying click once")
                _instant_scroll_and_click(d, tslr_locator)
                return False

        if not d.find_elements(By.ID, "district"):
            return False
        ftype = d.execute_script("var e=document.querySelector('#formType'); return e ? e.value : '';")
        if ftype != "TSLR":
            return False
        return all(d.find_elements(By.CSS_SELECTOR, sel) for _, sel, *_ in CHAIN[:5])

    try:
        wait.until(_form_ready)
    except TimeoutException as e:
        shot = _save_debug(driver, "tslr_sel_timeout", stage="wait_view_chitta", exc=e)
        cur = (driver.current_url or "").lower()
        if "viewchitta" in cur:
            raise FetchError(
                f"eservices.tn.gov.in opened ViewChitta without the expected TSLR form fields. Debug: {shot}",
                502,
                "form_not_found",
            )
        raise FetchError(
            f"eservices.tn.gov.in timed out while opening the TSLR form (still at {driver.current_url}). Debug: {shot}",
            504,
            "portal_timeout",
        )
    _check_portal_restrictions(driver, "wait_view_chitta")


def _advance(state: dict) -> dict:
    """Select each TSLR dropdown in turn; return 'choose' whenever user input is needed."""
    driver, want = state["driver"], state["want"]
    if _captcha_visible(driver):
        _raise_captcha(driver, state)

    for key, sel, what, code_key in CHAIN:
        if key in state["done"]:
            continue
        state["stage"] = f"fill_field:{key}"
        try:
            el = WebDriverWait(driver, 15, ignored_exceptions=_NAV_IGNORED).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, sel))
            )
        except TimeoutException as e:
            shot = _save_debug(driver, f"tslr_sel_missing_{key}", stage=state["stage"], exc=e)
            raise FetchError(f"TSLR form field '{what}' was not found on eservices.tn.gov.in. Debug: {shot}", 502, "form_not_found")

        if (el.tag_name or "").upper() != "SELECT":
            if key == "survey_no":
                if not want.get("survey_no"):
                    state["current_field"] = key
                    return {"status": "need", "field": key, "label": what, "picked": state["picked"]}
                el.clear()
                el.send_keys(want["survey_no"])
                driver.execute_script("arguments[0].dispatchEvent(new Event('change', {bubbles:true}));", el)
                state["done"].add("survey_no")
                continue
            raise FetchError(f"The {what} field on the TSLR form has an unexpected tag '{el.tag_name}'.", 502, "form_not_found")

        opts = _wait_for_options(driver, sel, what.lower(), state["stage"])
        wanted = str(want.get(key) or "").strip()
        code = str(want.get(code_key) or "").strip() if code_key else ""

        match = None
        if wanted or code:
            match = _match_option(opts, code, wanted, key)
        elif len(opts) == 1 and key == "subdiv_no":
            match = opts[0]["value"]

        if not match:
            log.info("[tslr-sel] %s: asking user (%d portal options)", what, len(opts))
            state["step"] = f"choose:{key}"
            state["current_field"] = key
            return {
                "status": "choose",
                "field": key,
                "label": what,
                "options": opts[:400],
                "given": wanted,
                "picked": state["picked"],
            }

        picked = _select_by_value(driver, sel, match)
        if not picked:
            state["current_field"] = key
            return {
                "status": "choose",
                "field": key,
                "label": what,
                "options": opts[:400],
                "given": wanted,
                "picked": state["picked"],
            }
        state["picked"][key] = next((o["label"] for o in opts if o["value"] == picked), picked)
        state["done"].add(key)
        log.info("[tslr-sel] %s selected", what)

    if _captcha_visible(driver):
        _raise_captcha(driver, state)

    state["current_field"] = None
    if want.get("mobile_no"):
        return send_otp(state, want["mobile_no"])
    state["step"] = "filled"
    return {"status": "filled", "picked": state["picked"]}


def start_search(state: dict, payload: dict) -> dict:
    want = {k: str(v).strip() for k, v in payload.items() if v not in (None, "")}
    dl_dir = str(_session_download_dir(state))
    state.update(
        want=want,
        done=set(),
        picked={},
        step="starting",
        stage="init",
        current_field="district",
        otp_sent=False,
        otp_verified=False,
        match_key=want.get("survey_no", ""),
        pdf_available=False,
        pdf_sha256=None,
        pdf_source=None,
        pdf_message=None,
        dl_dir=dl_dir,
    )
    log.info("[tslr-sel] start session (engine=selenium)")
    driver = _create_driver(dl_dir)
    state["driver"] = driver
    try:
        _open_tslr_form(driver, state)
        return _advance(state)
    except FetchError:
        raise
    except TimeoutException as e:
        shot = _save_debug(driver, "tslr_sel_timeout", stage=state.get("stage", "start"), exc=e)
        raise FetchError(
            f"eservices.tn.gov.in timed out while opening the TSLR form: {e.msg or e} (debug: {shot})",
            504,
            "portal_timeout",
        )
    except WebDriverException as e:
        shot = _save_debug(driver, "tslr_sel_webdriver_err", stage=state.get("stage", "start"), exc=e)
        raise FetchError(
            f"Selenium browser error while opening the TSLR form: {e.msg or e} (debug: {shot})",
            500,
            "internal_error",
        )


def get_options(state: dict, field: str | None = None) -> dict:
    """Return live portal <option> list for `field` (or the current pending field)."""
    driver = state["driver"]
    target = field or state.get("current_field") or "district"
    if target not in CHAIN_MAP:
        raise FetchError(f"Unknown TSLR field '{target}'.", 400, "form_not_found")
    sel, what, _ = CHAIN_MAP[target]
    opts = _read_options(driver, sel)
    return {"field": target, "label": what, "options": opts[:400], "picked": state.get("picked", {})}


def choose(state: dict, field: str, value: str) -> dict:
    if field not in CHAIN_MAP and field != "mobile_no":
        raise FetchError(f"Unknown TSLR field '{field}'.", 400, "form_not_found")
    driver = state["driver"]
    idx_list = [k for k, *_ in CHAIN]
    if field in idx_list:
        pos = idx_list.index(field)
        for later_key in idx_list[pos:]:
            state["done"].discard(later_key)
            state["picked"].pop(later_key, None)
            if later_key != field:
                state["want"].pop(later_key, None)
        state["otp_sent"] = False
        state["otp_verified"] = False

    state["want"][field] = value
    if field == "survey_no":
        state["match_key"] = value
    try:
        return _advance(state)
    except FetchError:
        raise
    except TimeoutException as e:
        shot = _save_debug(driver, "tslr_sel_choose_timeout", stage=state.get("stage", "choose"), exc=e)
        raise FetchError(
            f"eservices.tn.gov.in timed out during TSLR selection: {e.msg or e} (debug: {shot})",
            504,
            "portal_timeout",
        )
    except WebDriverException as e:
        shot = _save_debug(driver, "tslr_sel_choose_err", stage=state.get("stage", "choose"), exc=e)
        raise FetchError(
            f"Selenium error during TSLR selection: {e.msg or e} (debug: {shot})",
            500,
            "internal_error",
        )


def _enable_and_flush_perf_logs(driver) -> None:
    """Enable CDP Network events and drain earlier entries so only current-step calls remain."""
    try:
        driver.execute_cdp_cmd("Network.enable", {})
    except Exception:
        pass
    try:
        driver.get_log("performance")
    except Exception:
        pass


def send_otp(state: dict, mobile_no: str) -> dict:
    if not re.fullmatch(r"\d{10}", mobile_no or ""):
        raise FetchError("Enter a 10-digit mobile number.", 400, "otp_required")
    driver = state["driver"]
    diag = _diag(state)
    state["stage"] = "send_otp"
    if _captcha_visible(driver):
        _raise_captcha(driver, state)

    state["otp_verified"] = False
    try:
        _enable_and_flush_perf_logs(driver)
        mob_box = WebDriverWait(driver, 10, ignored_exceptions=_NAV_IGNORED).until(
            EC.visibility_of_element_located((By.ID, "mobileno"))
        )
        mob_box.clear()
        mob_box.send_keys(mobile_no)
        _instant_scroll_and_click(driver, (By.ID, "getotp"))
        log.info("[tslr-sel] Get OTP clicked")

        deadline = time.time() + OTP_WAIT_S
        while time.time() < deadline:
            _check_portal_restrictions(driver, "send_otp")
            if _captcha_visible(driver):
                _raise_captcha(driver, state)
            alert = _dismiss_alert(driver)
            if alert:
                _inspect_perf_logs(driver, str(state.get("session_id") or ""), "send_otp", diag)
                diag["required_fields_present"] = _form_fields_presence(driver)
                if OTP_LIMIT_RE.search(alert):
                    diag.update(
                        otp_request_result="rate_limited",
                        otp_alert_message=_scrub(alert),
                        failure_stage="send_otp",
                    )
                    _save_debug(driver, "tslr_sel_send_otp_limit", stage="send_otp")
                    _write_session_diag(state)
                    raise FetchError(
                        f"eservices.tn.gov.in says: {alert}. This mobile number has reached its OTP limit; "
                        f"try again later or use another number.",
                        429,
                        "rate_limited",
                    )
                if not OTP_OK_RE.search(alert):
                    diag.update(
                        otp_request_result="failed",
                        otp_alert_message=_scrub(alert),
                        failure_stage="send_otp",
                    )
                    shot = _save_debug(driver, "tslr_sel_send_otp_alert", stage="send_otp")
                    _write_session_diag(state)
                    print(
                        f"[tslr-sel] send_otp portal alert: status={diag.get('gov_response_status')} "
                        f"ctype={diag.get('gov_response_content_type')!r} msg={_scrub(alert)!r} debug={shot}",
                        flush=True,
                    )
                    raise FetchError(f"eservices.tn.gov.in says: {alert}", 400, "otp_required")
                state["step"] = "otp_sent"
                state["otp_sent"] = True
                diag.update(otp_request_result="sent", otp_alert_message=_scrub(alert), failure_stage=None)
                _write_session_diag(state)
                return {"status": "otp_sent", "picked": state.get("picked", {}),
                        "otp_confirmed": True, "otp_message": alert, "countdown_seconds": 120}

            sms = ""
            cd = ""
            try:
                sms = (driver.find_element(By.ID, "smsmsg").text or "").strip()
                cd = (driver.find_element(By.ID, "countdown").text or "").strip()
            except Exception:
                pass
            if OTP_OK_RE.search(sms) or TIMER_RE.search(cd):
                state["step"] = "otp_sent"
                state["otp_sent"] = True
                diag.update(otp_request_result="sent", otp_alert_message=_scrub(sms), failure_stage=None)
                _write_session_diag(state)
                return {
                    "status": "otp_sent",
                    "picked": state.get("picked", {}),
                    "otp_confirmed": True,
                    "otp_message": sms or "OTP sent (timer started)",
                    "countdown_seconds": 120,
                }
            time.sleep(0.3)

        otp_enabled = False
        try:
            otp_el = driver.find_element(By.ID, "otp")
            otp_enabled = otp_el.is_displayed() and otp_el.is_enabled()
        except Exception:
            pass
        _inspect_perf_logs(driver, str(state.get("session_id") or ""), "send_otp", diag)
        state["step"] = "otp_sent"
        state["otp_sent"] = bool(otp_enabled)
        _write_session_diag(state)
        return {
            "status": "otp_sent",
            "picked": state.get("picked", {}),
            "otp_confirmed": otp_enabled,
            "otp_message": "",
            "countdown_seconds": 120 if otp_enabled else 0,
        }
    except FetchError:
        _write_session_diag(state)
        raise
    except TimeoutException as e:
        _inspect_perf_logs(driver, str(state.get("session_id") or ""), "send_otp", diag)
        diag.update(otp_request_result="timeout", failure_stage="send_otp")
        _write_session_diag(state)
        shot = _save_debug(driver, "tslr_sel_send_otp_timeout", stage="send_otp", exc=e)
        raise FetchError(f"eservices.tn.gov.in timed out while requesting OTP. Debug: {shot}", 504, "portal_timeout")
    except WebDriverException as e:
        diag.update(otp_request_result="error", failure_stage="send_otp")
        _write_session_diag(state)
        shot = _save_debug(driver, "tslr_sel_send_otp_err", stage="send_otp", exc=e)
        raise FetchError(f"eservices.tn.gov.in: could not request the OTP: {e.msg or e} (debug: {shot})", 500, "internal_error")


def verify_otp(state: dict, otp_text: str) -> dict:
    """Verify the user-supplied OTP on eservices.tn.gov.in without advancing past verification."""
    clean_otp = (otp_text or "").strip()
    if not clean_otp:
        raise FetchError("Enter the OTP.", 400, "otp_required")
    driver = state.get("driver")
    if driver is None:
        raise FetchError("TSLR browser session is not active.", 409, "session_expired")
    diag = _diag(state)
    state["stage"] = "verify_otp"
    if _third_party_captcha_visible(driver) or (_first_party_captcha_visible(driver) and not _is_captcha_relay_authorized()):
        diag.update(otp_verification_result="captcha_required", failure_stage="verify_otp")
        _raise_captcha(driver, state)

    state["otp_verified"] = False
    try:
        _enable_and_flush_perf_logs(driver)
        otp_box = WebDriverWait(driver, 10, ignored_exceptions=_NAV_IGNORED).until(
            EC.element_to_be_clickable((By.ID, "otp"))
        )
        otp_box.clear()
        otp_box.send_keys(clean_otp)
        _instant_scroll_and_click(driver, (By.ID, "verifyotp"))
        log.info("[tslr-sel] Verify OTP clicked")

        reply = ""
        verified_ui = False
        sub_btn_seen = False
        deadline = time.time() + OTP_WAIT_S
        while time.time() < deadline:
            _check_portal_restrictions(driver, "verify_otp")
            if _third_party_captcha_visible(driver):
                diag.update(otp_verification_result="captcha_required", failure_stage="verify_otp")
                _raise_captcha(driver, state)
            reply = _dismiss_alert(driver)
            if reply:
                verified_ui = bool(_OTP_VERIFY_OK_RE.search(reply))
                break
            sub_btns = [b for b in driver.find_elements(By.ID, "fin_sub_btn") if b.is_displayed()]
            if sub_btns:
                sub_btn_seen = True
                # #fin_sub is made visible right before SweetAlert2 opens the success confirmation popup.
                # Wait briefly so the popup is captured and dismissed cleanly instead of blocking Submit.
                swal_deadline = time.time() + 1.5
                while time.time() < swal_deadline:
                    reply = _dismiss_alert(driver)
                    if reply:
                        verified_ui = bool(_OTP_VERIFY_OK_RE.search(reply))
                        break
                    time.sleep(0.15)
                else:
                    verified_ui = True
                break
            time.sleep(0.25)

        if reply and not _OTP_VERIFY_OK_RE.search(reply):
            _inspect_perf_logs(driver, str(state.get("session_id") or ""), "verify_otp", diag)
            diag.update(
                otp_verification_result="failed",
                otp_alert_message=_scrub(reply),
                otp_submit_btn_visible=sub_btn_seen,
                failure_stage="verify_otp",
            )
            _save_debug(driver, "tslr_sel_verify_alert", stage="verify_otp")
            if OTP_LIMIT_RE.search(reply):
                state["step"] = "rate_limited"
                diag["otp_verification_result"] = "rate_limited"
                raise FetchError(f"eservices.tn.gov.in says: {reply}", 429, "rate_limited")
            if _EXPIRED_OTP_RE.search(reply):
                state["step"] = "otp_expired"
                diag["otp_verification_result"] = "expired"
                raise FetchError(f"eservices.tn.gov.in says: {reply}", 400, "otp_expired")
            state["step"] = "otp_failed"
            raise FetchError(f"eservices.tn.gov.in says: {reply}", 400, "invalid_otp")

        if not verified_ui:
            state["step"] = "otp_failed"
            diag.update(
                otp_verification_result="failed",
                otp_alert_message=_scrub(reply),
                otp_submit_btn_visible=sub_btn_seen,
                failure_stage="verify_otp",
            )
            raise FetchError(
                "eservices.tn.gov.in did not confirm OTP verification.",
                400,
                "invalid_otp",
            )

        if _third_party_captcha_visible(driver):
            diag.update(otp_verification_result="captcha_required", failure_stage="verify_otp")
            _raise_captcha(driver, state)

        # Allow a brief beat for post-OTP #captcha_part rendering on eservices.tn.gov.in.
        if not _first_party_captcha_visible(driver):
            cap_wait = time.time() + 0.4
            while time.time() < cap_wait:
                if _captcha_visible(driver):
                    break
                time.sleep(0.1)

        if _third_party_captcha_visible(driver):
            diag.update(otp_verification_result="captcha_required", failure_stage="verify_otp")
            _raise_captcha(driver, state)

        sub_btn_seen = sub_btn_seen or any(b.is_displayed() for b in driver.find_elements(By.ID, "fin_sub_btn"))
        state["otp_verified"] = True
        diag.update(
            otp_verification_result="verified",
            otp_alert_message=_scrub(reply),
            otp_submit_btn_visible=bool(sub_btn_seen),
            failure_stage=None,
            error_traceback=None,
        )

        if _first_party_captcha_visible(driver):
            if not _is_captcha_relay_authorized():
                state["otp_verified"] = False
                diag.update(
                    otp_verification_result="captcha_required",
                    captcha_detected=True,
                    captcha_relay_authorized=False,
                    failure_stage="verify_otp",
                )
                _raise_captcha(driver, state)
            img_b64 = _wait_and_extract_captcha_image(driver, 5.0)
            state["step"] = "captcha_required"
            state["captcha_pending"] = True
            diag.update(captcha_detected=True, captcha_relay_authorized=True)
            _write_session_diag(state)
            log.info("[tslr-sel] OTP verified; genuine first-party CAPTCHA captured for PlotChoice UI")
            return {
                "status": "captcha_required",
                "otp_verified": True,
                "captcha_required": True,
                "captcha_image_base64": img_b64,
                "message": reply or "OTP verified. Enter the government CAPTCHA to retrieve TSLR.",
                "picked": state.get("picked", {}),
                "diagnostics": dict(diag),
            }

        state["step"] = "otp_verified"
        state["captcha_pending"] = False
        _write_session_diag(state)
        log.info(
            "[tslr-sel] OTP verification confirmed (submit_btn_visible=%s, msg=%s)",
            sub_btn_seen,
            _scrub(reply) or "none",
        )
        return {
            "status": "otp_verified",
            "otp_verified": True,
            "message": reply or "OTP verified by eservices.tn.gov.in.",
            "picked": state.get("picked", {}),
            "diagnostics": dict(diag),
        }
    except FetchError:
        _write_session_diag(state)
        raise
    except TimeoutException as e:
        diag.update(
            otp_verification_result="timeout",
            failure_stage="verify_otp",
            error_traceback=_scrub(traceback.format_exc(limit=6)),
        )
        _write_session_diag(state)
        shot = _save_debug(driver, "tslr_sel_verify_timeout", stage="verify_otp", exc=e)
        raise FetchError(f"eservices.tn.gov.in timed out while verifying OTP. Debug: {shot}", 504, "portal_timeout")
    except WebDriverException as e:
        diag.update(
            otp_verification_result="error",
            failure_stage="verify_otp",
            error_traceback=_scrub(traceback.format_exc(limit=6)),
        )
        _write_session_diag(state)
        shot = _save_debug(driver, "tslr_sel_verify_err", stage="verify_otp", exc=e)
        raise FetchError(f"Selenium error verifying OTP: {e.msg or e} (debug: {shot})", 500, "internal_error")


def _find_result_table(driver, match_key: str, raw_text_len: int) -> str | None:
    """Return innerHTML of the primary extract table, excluding wrapper/disclaimer tables."""
    tables = driver.find_elements(By.TAG_NAME, "table")
    best_html, best_len = None, -1
    key = (match_key or "").strip()
    for tbl in tables:
        try:
            text = (tbl.text or "").strip()
            if not text:
                continue
            low = text.lower()
            if any(m.lower() in low for m in view_patta_service.NOTE_TABLE_MARKERS):
                continue
            if raw_text_len and len(text) > raw_text_len * 0.85:
                continue
            if key and key not in text:
                continue
            html = tbl.get_attribute("innerHTML") or ""
            if len(html) > best_len:
                best_html, best_len = html, len(html)
        except Exception:
            continue

    if best_html is None and key:
        return _find_result_table(driver, "", raw_text_len)
    return best_html


def _store_original_pdf(
    pdf_bytes: bytes, sid: str, source: str, diag: dict | None = None
) -> tuple[bool, str | None, str]:
    """Validate %PDF- bytes, compute SHA-256, and save unmodified to download_path(sid)."""
    if not pdf_bytes:
        return False, None, ""
    raw = pdf_bytes if pdf_bytes.startswith(b"%PDF-") else pdf_bytes.lstrip()
    sig_ok = raw.startswith(b"%PDF-")
    if diag is not None:
        diag["pdf_signature_valid"] = sig_ok
    if not sig_ok:
        return False, None, ""
    digest = hashlib.sha256(raw).hexdigest()
    TSLR_DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    out_path = download_path(sid)
    with open(out_path, "wb") as f:
        f.write(raw)
    if diag is not None:
        diag.update(
            pdf_detected=True,
            pdf_signature_valid=True,
            pdf_bytes=len(raw),
            pdf_sha256=digest,
            pdf_source=source,
        )
    log.info("[tslr-sel] saved original government PDF (%d bytes, sha256=%s, source=%s)", len(raw), digest, source)
    return True, digest, source


def _is_relevant_portal_response(url: str, mime: str, ctype: str, disp: str) -> bool:
    low_url = (url or "").lower()
    return (
        "application/pdf" in mime
        or "application/pdf" in ctype
        or ".pdf" in disp.lower()
        or ".pdf" in low_url.split("?", 1)[0]
        or "getlanddetails" in low_url
        or "getordercopy" in low_url
        or "viewchitta" in low_url
        or "api/auth/token" in low_url
        or "api/auth/otp-token" in low_url
        or "api/getotp" in low_url
        or "api/verifyotp" in low_url
        or "captcha" in low_url
    )


def _inspect_perf_logs(driver, sid: str, window_label: str, diag: dict) -> tuple[bool, str | None, str]:
    """Drain CDP performance logs on the active window, recording metadata and capturing any genuine PDF body."""
    try:
        entries = driver.get_log("performance")
    except Exception:
        return False, None, ""

    gov_responses = diag.setdefault("gov_responses", [])
    candidates = diag.setdefault("pdf_candidates_checked", [])

    for entry in entries:
        try:
            msg = json.loads(entry["message"]).get("message", {})
        except Exception:
            continue
        if msg.get("method") != "Network.responseReceived":
            continue
        params = msg.get("params", {})
        resp = params.get("response", {})
        url = str(resp.get("url") or "")
        mime = str(resp.get("mimeType") or "").lower()
        headers = {str(k).lower(): str(v) for k, v in (resp.get("headers") or {}).items()}
        ctype = headers.get("content-type", "").lower()
        disp = headers.get("content-disposition", "")
        status = resp.get("status")

        if _is_relevant_portal_response(url, mime, ctype, disp):
            sanitized = _sanitize_url(url)
            low_url = url.lower()
            gov_responses.append(
                {
                    "window": window_label,
                    "url": sanitized,
                    "status": status,
                    "content_type": ctype or mime,
                    "mime_type": mime,
                    "content_disposition": _scrub(disp[:120]) if disp else "",
                }
            )
            if (
                "getlanddetails" in low_url
                or "api/auth/otp-token" in low_url
                or "api/getotp" in low_url
                or "api/verifyotp" in low_url
                or "application/pdf" in ctype
                or "application/pdf" in mime
            ):
                diag["gov_response_status"] = status
                diag["gov_response_content_type"] = ctype or mime

        is_pdf_candidate = (
            "application/pdf" in mime
            or "application/pdf" in ctype
            or ".pdf" in disp.lower()
            or ("octet-stream" in ctype and ("pdf" in url.lower() or "getlanddetails" in url.lower()))
        )
        req_id = params.get("requestId")
        if not req_id or not is_pdf_candidate:
            continue

        candidates.append(f"cdp:{window_label}:{_sanitize_url(url)}")
        try:
            body = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": req_id})
            raw = base64.b64decode(body["body"]) if body.get("base64Encoded") else body.get("body", "").encode("latin-1")
            ok, sha, src = _store_original_pdf(raw, sid, "portal_network_pdf", diag)
            if ok:
                return ok, sha, src
        except Exception:
            continue

    return False, None, ""


def _inspect_download_dir_for_pdf(state: dict, sid: str, diag: dict, wait_s: float = 3.0) -> tuple[bool, str | None, str]:
    """Wait briefly for Chrome downloads in this session's isolated folder and check for %PDF- files."""
    dl_dir = state.get("dl_dir")
    if not dl_dir or not os.path.isdir(dl_dir):
        return False, None, ""
    deadline = time.time() + wait_s
    while time.time() < deadline:
        entries = os.listdir(dl_dir)
        in_flight = any(name.endswith((".crdownload", ".tmp")) for name in entries)
        files = [
            os.path.join(dl_dir, n)
            for n in entries
            if os.path.isfile(os.path.join(dl_dir, n)) and not n.endswith((".crdownload", ".tmp"))
        ]
        if files and not in_flight:
            files.sort(key=os.path.getmtime, reverse=True)
            for path in files:
                try:
                    with open(path, "rb") as f:
                        head = f.read(16)
                        if head.lstrip().startswith(b"%PDF-"):
                            f.seek(0)
                            raw = f.read()
                            diag.setdefault("pdf_candidates_checked", []).append(f"download:{os.path.basename(path)}")
                            ok, sha, src = _store_original_pdf(raw, sid, "portal_download", diag)
                            if ok:
                                return ok, sha, src
                except OSError:
                    continue
            if all(not p.lower().endswith(".pdf") for p in files):
                break
        if not in_flight and not files:
            break
        time.sleep(0.25)
    return False, None, ""


def _inspect_dom_for_pdf(driver, sid: str, diag: dict) -> tuple[bool, str | None, str]:
    """Inspect active window (and same-origin frames) for Chrome PDF viewer, blob URLs, data URIs, or download links."""
    try:
        dom_info = driver.execute_script(
            """
            function collect(doc, baseHref, outUrls, controls) {
                if (!doc) return;
                try {
                    if (doc.contentType && doc.contentType.toLowerCase().indexOf('pdf') !== -1) {
                        outUrls.push(baseHref);
                    }
                } catch (e) {}
                doc.querySelectorAll('embed, iframe, object, a[href], button, [onclick]').forEach(function(el) {
                    var tag = (el.tagName || '').toLowerCase();
                    var u = el.getAttribute('src') || el.getAttribute('data') || el.getAttribute('href') || '';
                    var t = (el.getAttribute('type') || '').toLowerCase();
                    var dl = el.hasAttribute('download');
                    var label = ((el.innerText || el.value || el.id || '') + '').trim().slice(0, 60);
                    controls.push(tag + (el.id ? '#' + el.id : '') + (t ? '[' + t + ']' : '') + (label ? ':' + label : ''));
                    if (u && !/^(#|javascript:)/i.test(u)) {
                        if (dl || t.indexOf('pdf') !== -1 || u.indexOf('blob:') === 0 || u.indexOf('data:application/pdf') === 0 || /\\.pdf(\\?|$)|pdf|download/i.test(u)) {
                            try { outUrls.push(new URL(u, baseHref).href); } catch (e) {}
                        }
                    }
                    if (tag === 'iframe') {
                        try {
                            if (el.contentDocument) collect(el.contentDocument, el.contentWindow.location.href || baseHref, outUrls, controls);
                        } catch (e) {}
                    }
                });
            }
            var urls = [], controls = [];
            collect(document, window.location.href, urls, controls);
            return {
                contentType: document.contentType || '',
                urls: Array.from(new Set(urls)),
                controls: controls.slice(0, 25),
            };
            """
        ) or {}
    except Exception:
        return False, None, ""

    diag["document_content_type"] = dom_info.get("contentType") or ""
    if dom_info.get("controls"):
        diag["portal_controls_found"] = [_scrub(c) for c in dom_info["controls"]]

    candidates = dom_info.get("urls") or []
    checked = diag.setdefault("pdf_candidates_checked", [])
    for pdf_url in candidates[:6]:
        checked.append(f"dom:{_sanitize_url(pdf_url)}")
        try:
            fetched = driver.execute_async_script(
                """
                var url = arguments[0], done = arguments[arguments.length - 1];
                fetch(url, { credentials: 'include' })
                  .then(function(r) {
                    var ct = (r.headers.get('content-type') || '').toLowerCase();
                    var st = r.status;
                    return r.blob().then(function(blob) {
                      var rd = new FileReader();
                      rd.onloadend = function() {
                        var res = typeof rd.result === 'string' ? rd.result : '';
                        var idx = res.indexOf(',');
                        done({ status: st, ct: ct, b64: idx !== -1 ? res.slice(idx + 1) : '' });
                      };
                      rd.onerror = function() { done(null); };
                      rd.readAsDataURL(blob);
                    });
                  })
                  .catch(function() { done(null); });
                """,
                pdf_url,
            )
            if fetched and fetched.get("b64"):
                if fetched.get("status") and not diag.get("gov_response_status"):
                    diag["gov_response_status"] = fetched.get("status")
                if fetched.get("ct") and not diag.get("gov_response_content_type"):
                    diag["gov_response_content_type"] = fetched.get("ct")
                raw = base64.b64decode(fetched["b64"])
                ok, sha, src = _store_original_pdf(raw, sid, "portal_embedded_pdf", diag)
                if ok:
                    return ok, sha, src
        except Exception:
            continue

    return False, None, ""


def _capture_original_pdf(
    driver, state: dict, sid: str, diag: dict, pre_captured: tuple[bool, str | None, str] | None = None
) -> tuple[bool, str | None, str]:
    """Inspect downloads, CDP network responses, and authenticated DOM for a genuine government PDF.

    Never generates a replacement PDF from HTML or screenshots.
    """
    if pre_captured and pre_captured[0]:
        return pre_captured

    ok, sha, src = _inspect_download_dir_for_pdf(state, sid, diag, wait_s=3.0)
    if ok:
        return ok, sha, src

    ok, sha, src = _inspect_perf_logs(driver, sid, "popup", diag)
    if ok:
        return ok, sha, src

    ok, sha, src = _inspect_dom_for_pdf(driver, sid, diag)
    if ok:
        return ok, sha, src

    # Re-check download dir once in case fetching/inspecting a blob/link triggered a Chrome download.
    return _inspect_download_dir_for_pdf(state, sid, diag, wait_s=1.0)


def _form_fields_presence(driver) -> dict[str, bool]:
    """Return non-sensitive booleans indicating required portal form fields are populated."""
    try:
        return driver.execute_script(
            """
            var ids = ['district', 'taluk', 'village', 'wardno', 'blockno', 'surveyno_urb', 'subdvnno_urb', 'mobileno', 'otp'];
            var out = {};
            ids.forEach(function(k) {
                var el = document.getElementById(k);
                out[k] = Boolean(el && el.value && String(el.value).trim() && String(el.value).trim() !== '0');
            });
            return out;
            """
        ) or {}
    except Exception:
        return {}


def refresh_captcha(state: dict) -> dict:
    """Request a fresh genuine first-party CAPTCHA from the portal in the same Selenium session."""
    driver = state.get("driver")
    if driver is None:
        raise FetchError("TSLR browser session is no longer active.", 409, "session_expired")
    if not _is_captcha_relay_authorized():
        _raise_captcha(driver, state)
    if state.get("otp_verified") is not True:
        raise FetchError("OTP verification is required before refreshing CAPTCHA.", 403, "otp_required")
    if _third_party_captcha_visible(driver):
        _raise_captcha(driver, state)

    state["stage"] = "refresh_captcha"
    prev_src = _read_captcha_img_src(driver)
    refresh_btns = [b for b in driver.find_elements(By.ID, "captcha_refresh") if b.is_displayed()]
    if not refresh_btns:
        raise FetchError("Portal CAPTCHA refresh button was not found on eservices.tn.gov.in.", 502, "captcha_required")

    _instant_scroll_and_click(driver, (By.ID, "captcha_refresh"))
    cap_inp = _find_captcha_input(driver)
    if cap_inp is not None:
        try:
            cap_inp.clear()
        except Exception:
            pass

    deadline = time.time() + 6.0
    while time.time() < deadline:
        cur_src = _read_captcha_img_src(driver)
        if cur_src and cur_src != prev_src:
            break
        time.sleep(0.2)

    img_b64 = _wait_and_extract_captcha_image(driver, 4.0)
    state["step"] = "captcha_required"
    state["captcha_pending"] = True
    log.info("[tslr-sel] Genuine CAPTCHA refreshed on authenticated session")
    return {
        "status": "captcha_required",
        "captcha_required": True,
        "captcha_image_base64": img_b64,
        "picked": state.get("picked", {}),
    }


def submit_request(state: dict, sid: str, captcha_text: str = "") -> dict:
    """Submit the TSLR form after genuine OTP (and optional first-party CAPTCHA) verification."""
    diag = _diag(state)
    if state.get("otp_verified") is not True:
        diag.update(final_submit_result="blocked_unverified", failure_stage="verify_otp")
        raise FetchError(
            "OTP verification is required before submitting the TSLR request.",
            403,
            "otp_required",
        )
    driver = state.get("driver")
    if driver is None:
        diag.update(final_submit_result="session_missing", failure_stage="verify_session")
        raise FetchError("TSLR browser session is no longer active.", 409, "session_expired")
    try:
        before_handles_list = list(driver.window_handles)
    except WebDriverException as e:
        diag.update(
            final_submit_result="session_dead",
            failure_stage="verify_session",
            error_traceback=_scrub(traceback.format_exc(limit=6)),
        )
        raise FetchError(f"TSLR browser session closed unexpectedly before submit: {e.msg or e}", 409, "session_expired")

    state["stage"] = "submit_request"
    diag.update(
        final_submit_clicked=False,
        final_submit_result=None,
        final_submit_message=None,
        final_url=None,
        final_title=None,
        document_content_type=None,
        window_handles_before=len(before_handles_list),
        window_handles_after=len(before_handles_list),
        popup_detected=False,
        gov_responses=[],
        gov_response_status=None,
        gov_response_content_type=None,
        pdf_candidates_checked=[],
        portal_controls_found=[],
        pdf_detected=False,
        pdf_signature_valid=False,
        pdf_bytes=None,
        pdf_sha256=None,
        pdf_source=None,
        result_text_preview=None,
        failure_stage=None,
        error_traceback=None,
    )

    if _third_party_captcha_visible(driver):
        diag.update(final_submit_result="captcha_required", failure_stage="submit_request")
        _raise_captcha(driver, state)

    has_fp_captcha = _first_party_captcha_visible(driver)
    if has_fp_captcha and not _is_captcha_relay_authorized():
        diag.update(final_submit_result="captcha_required", captcha_relay_authorized=False, failure_stage="submit_request")
        _raise_captcha(driver, state)

    try:
        # Clear any leftover OTP-verified confirmation popup before clicking Submit.
        pre_alert = _dismiss_alert(driver)
        if pre_alert and not _OTP_VERIFY_OK_RE.search(pre_alert):
            diag.update(
                final_submit_result="pre_submit_alert",
                final_submit_message=_scrub(pre_alert),
                failure_stage="pre_submit",
            )
            raise FetchError(f"eservices.tn.gov.in says: {pre_alert}", 400, "invalid_otp")

        prev_captcha_src = ""
        if has_fp_captcha:
            clean_cap = (captcha_text or "").strip()
            if not clean_cap:
                img_b64 = _wait_and_extract_captcha_image(driver, 4.0)
                state["step"] = "captcha_required"
                state["captcha_pending"] = True
                return {
                    "status": "captcha_required",
                    "captcha_required": True,
                    "captcha_image_base64": img_b64,
                    "message": "Enter the CAPTCHA shown on eservices.tn.gov.in.",
                    "picked": state.get("picked", {}),
                    "diagnostics": dict(diag),
                }
            cap_inp = _find_captcha_input(driver)
            if cap_inp is None:
                raise FetchError("CAPTCHA input box was not found on eservices.tn.gov.in.", 502, "captcha_required")
            prev_captcha_src = _read_captcha_img_src(driver)
            cap_inp.clear()
            cap_inp.send_keys(clean_cap)
            driver.execute_script(
                "arguments[0].dispatchEvent(new Event('input', {bubbles:true}));"
                "arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
                cap_inp,
            )
            state["captcha_pending"] = True
            diag["captcha_submitted"] = True

        diag["required_fields_present"] = _form_fields_presence(driver)
        _enable_and_flush_perf_logs(driver)

        opener_handle = driver.current_window_handle
        before_handles = set(driver.window_handles)
        diag["window_handles_before"] = len(before_handles)
        before_len = len(_body_text(driver))

        WebDriverWait(driver, 10, ignored_exceptions=_NAV_IGNORED).until(
            EC.element_to_be_clickable((By.ID, "fin_sub_btn"))
        )
        _instant_scroll_and_click(driver, (By.ID, "fin_sub_btn"))
        diag["final_submit_clicked"] = True
        log.info("[tslr-sel] Submit clicked - waiting for genuine portal response")

        popup_handle = None
        alert_msg = ""
        btn_disabled_seen = False
        deadline = time.time() + RESULT_WAIT_S
        while time.time() < deadline:
            _check_portal_restrictions(driver, "submit_request")
            if _third_party_captcha_visible(driver):
                diag.update(final_submit_result="captcha_required", failure_stage="submit_request")
                _raise_captcha(driver, state)
            if not has_fp_captcha and _first_party_captcha_visible(driver):
                if not _is_captcha_relay_authorized():
                    diag.update(final_submit_result="captcha_required", failure_stage="submit_request")
                    _raise_captcha(driver, state)
                img_b64 = _wait_and_extract_captcha_image(driver, 4.0)
                state["step"] = "captcha_required"
                state["captcha_pending"] = True
                return {
                    "status": "captcha_required",
                    "captcha_required": True,
                    "captcha_image_base64": img_b64,
                    "message": "eservices.tn.gov.in is requesting CAPTCHA verification.",
                    "picked": state.get("picked", {}),
                    "diagnostics": dict(diag),
                }
            new_handles = [h for h in driver.window_handles if h not in before_handles]
            if new_handles:
                popup_handle = new_handles[-1]
                diag["popup_detected"] = True
                break
            alert_msg = _dismiss_alert(driver)
            if alert_msg:
                break
            if len(_body_text(driver)) > before_len + 100:
                diag["final_submit_result"] = "in_page_result"
                break
            try:
                is_dis = driver.execute_script("var b=document.getElementById('fin_sub_btn'); return b ? !!b.disabled : false;")
                if is_dis:
                    btn_disabled_seen = True
                elif btn_disabled_seen and time.time() > deadline - RESULT_WAIT_S + 2.0:
                    # Submit handler finished (finally re-enabled button) without popup/alert.
                    time.sleep(0.4)
                    new_handles = [h for h in driver.window_handles if h not in before_handles]
                    if new_handles:
                        popup_handle = new_handles[-1]
                        diag["popup_detected"] = True
                    alert_msg = _dismiss_alert(driver)
                    break
            except Exception:
                pass
            time.sleep(0.3)

        try:
            diag["window_handles_after"] = len(driver.window_handles)
        except Exception:
            pass

        if alert_msg:
            if has_fp_captcha and _CAPTCHA_WRONG_RE.search(alert_msg) and _first_party_captcha_visible(driver):
                # Wait briefly for portal auto-refresh after CAPTCHA rejection; trigger refresh if unchanged.
                ref_deadline = time.time() + 1.5
                while time.time() < ref_deadline:
                    cur_src = _read_captcha_img_src(driver)
                    if cur_src and cur_src != prev_captcha_src:
                        break
                    time.sleep(0.15)
                else:
                    refresh_btns = [b for b in driver.find_elements(By.ID, "captcha_refresh") if b.is_displayed()]
                    if refresh_btns:
                        _instant_scroll_and_click(driver, (By.ID, "captcha_refresh"))
                        time.sleep(0.4)
                cap_inp = _find_captcha_input(driver)
                if cap_inp is not None:
                    try:
                        cap_inp.clear()
                    except Exception:
                        pass
                new_img = _wait_and_extract_captcha_image(driver, 4.0)
                state["step"] = "captcha_wrong"
                state["captcha_pending"] = True
                diag.update(
                    final_submit_result="captcha_wrong",
                    final_submit_message=_scrub(alert_msg),
                    failure_stage="captcha_verification",
                )
                return {
                    "status": "captcha_wrong",
                    "message": f"eservices.tn.gov.in says: {alert_msg}",
                    "captcha_image_base64": new_img,
                    "picked": state.get("picked", {}),
                    "diagnostics": dict(diag),
                }

            state["step"] = "failed"
            diag.update(
                final_submit_result="portal_alert",
                final_submit_message=_scrub(alert_msg),
                final_url=_sanitize_url(driver.current_url or ""),
                final_title=driver.title or "",
                failure_stage="submit_request",
            )
            _inspect_perf_logs(driver, sid, "opener", diag)
            if _EXPIRED_OTP_RE.search(alert_msg):
                raise FetchError(f"eservices.tn.gov.in says: {alert_msg}", 400, "otp_expired")
            raise FetchError(f"eservices.tn.gov.in says: {alert_msg}", 400, "invalid_otp")

        # Drain opener CDP logs BEFORE switching to popup_handle (resetPage on opener can drop response bodies).
        opener_pdf = _inspect_perf_logs(driver, sid, "opener", diag)

        if popup_handle:
            diag["final_submit_result"] = "popup_opened"
            driver.switch_to.window(popup_handle)
            try:
                driver.execute_cdp_cmd("Network.enable", {})
            except Exception:
                pass
            WebDriverWait(driver, 15).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            WebDriverWait(driver, 10).until(
                lambda d: len(_body_text(d)) > 0
                or "pdf" in (d.execute_script("return document.contentType || ''") or "").lower()
                or bool(d.find_elements(By.CSS_SELECTOR, "embed, iframe, object"))
            )
            # Allow any document.write() inline scripts or download triggers inside the popup a moment to fire.
            time.sleep(0.6)
        elif not diag.get("final_submit_result"):
            diag["final_submit_result"] = "same_window"

        _check_portal_restrictions(driver, "submit_request")
        diag["final_url"] = _sanitize_url(driver.current_url or "")
        diag["final_title"] = driver.title or ""

        pdf_available, pdf_sha256, pdf_source = _capture_original_pdf(
            driver, state, sid, diag, pre_captured=opener_pdf
        )
        raw_text = _body_text(driver)
        diag["result_text_preview"] = _scrub(raw_text[:400])
        lowered = raw_text.lower()
        if not pdf_available and (len(raw_text) < 20 or any(m in lowered for m in view_patta_service.NO_RESULT_MARKERS)):
            state["step"] = "empty"
            diag.update(
                final_submit_result="no_result",
                failure_stage="portal_result_empty",
            )
            _save_debug(driver, "tslr_sel_empty_result", stage="submit_request")
            raise FetchError(
                "eservices.tn.gov.in returned no TSLR extract for this search. "
                "The OTP may be wrong/expired, or no record exists for these details.",
                404,
                "invalid_otp",
            )

        # Preserve sanitized HTML returned by the portal (for audit/reference only; never converted to PDF).
        TSLR_DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        try:
            with open(TSLR_DOWNLOAD_DIR / f"{sid}.html", "w", encoding="utf-8") as f:
                f.write(_scrub(driver.page_source or ""))
        except Exception:
            pass

        if not pdf_available:
            _save_debug(driver, "tslr_sel_html_only", stage="capture_pdf")

        table_html = _find_result_table(driver, state.get("match_key", ""), len(raw_text)) if raw_text else None
        parsed_fields, parsed_rows = parse_html_table(table_html) if table_html else ({}, [])

        state["pdf_available"] = pdf_available
        state["pdf_sha256"] = pdf_sha256
        state["pdf_source"] = pdf_source
        state["pdf_message"] = None if pdf_available else NO_PDF_MSG
        state["step"] = "success"
        state["captcha_pending"] = False
        diag["failure_stage"] = None if pdf_available else "capture_pdf_unavailable"

        log.info(
            "[tslr-sel] post-OTP submit summary: result=%s popup=%s handles=%s->%s url=%s title=%r "
            "gov_status=%s gov_ctype=%r doc_ctype=%r pdf_detected=%s sig_ok=%s bytes=%s source=%s",
            diag.get("final_submit_result"),
            diag.get("popup_detected"),
            diag.get("window_handles_before"),
            diag.get("window_handles_after"),
            diag.get("final_url"),
            diag.get("final_title"),
            diag.get("gov_response_status"),
            diag.get("gov_response_content_type"),
            diag.get("document_content_type"),
            diag.get("pdf_detected"),
            diag.get("pdf_signature_valid"),
            diag.get("pdf_bytes"),
            diag.get("pdf_source"),
        )

        try:
            summary = uploads.patta_summary(raw_text, parsed_rows) if raw_text else {}
        except Exception as e:
            log.warning("[tslr-sel] summary parsing failed (record still returned): %s", e)
            summary = {}

        land = a_register_service.classify(raw_text) if raw_text else {"verdict": "unknown", "flags": [], "labels": []}
        return {
            "status": "success",
            "engine": "selenium",
            "document_source": "eservices.tn.gov.in (TSLR Extract)",
            "raw_text": raw_text,
            "table_html": table_html,
            "fields": parsed_fields,
            "rows": parsed_rows,
            "pdf_available": pdf_available,
            "pdf_sha256": pdf_sha256,
            "pdf_source": pdf_source or None,
            "pdf_message": None if pdf_available else NO_PDF_MSG,
            "picked": state.get("picked", {}),
            "summary": summary,
            "land": land,
            "diagnostics": dict(diag),
        }
    except FetchError:
        raise
    except TimeoutException as e:
        diag.update(
            final_submit_result="timeout",
            failure_stage=state.get("stage", "submit_request"),
            error_traceback=_scrub(traceback.format_exc(limit=8)),
        )
        shot = _save_debug(driver, "tslr_sel_submit_timeout", stage=state.get("stage", "submit_request"), exc=e)
        raise FetchError(
            f"eservices.tn.gov.in timed out waiting for the TSLR extract: {e.msg or e} (debug: {shot})",
            504,
            "portal_timeout",
        )
    except WebDriverException as e:
        diag.update(
            final_submit_result="error",
            failure_stage=state.get("stage", "submit_request"),
            error_traceback=_scrub(traceback.format_exc(limit=8)),
        )
        shot = _save_debug(driver, "tslr_sel_submit_err", stage=state.get("stage", "submit_request"), exc=e)
        raise FetchError(
            f"Selenium error submitting TSLR request: {e.msg or e} (debug: {shot})",
            500,
            "internal_error",
        )
    finally:
        _write_session_diag(state, sid)
        if not state.get("captcha_pending"):
            _cleanup_download_dir(state)


def submit_otp(state: dict, sid: str, otp_text: str) -> dict:
    """Combined OTP verification + TSLR submission (kept for backwards compatibility)."""
    verify_otp(state, otp_text)
    return submit_request(state, sid)


def status_info(state: dict) -> dict:
    """Non-sensitive retrieval status for a TSLR session (never exposes cookies, tokens, or OTPs)."""
    return {
        "active": True,
        "engine": "selenium",
        "step": state.get("step", "unknown"),
        "stage": state.get("stage", "unknown"),
        "otp_sent": bool(state.get("otp_sent", False)),
        "otp_verified": bool(state.get("otp_verified", False)),
        "picked": state.get("picked", {}),
        "pdf_available": bool(state.get("pdf_available", False)),
        "pdf_sha256": state.get("pdf_sha256"),
        "pdf_message": state.get("pdf_message"),
        "diagnostics": state.get("diagnostics", {}),
    }


def download_path(sid: str) -> str:
    return str(TSLR_DOWNLOAD_DIR / f"{sid}.pdf")
