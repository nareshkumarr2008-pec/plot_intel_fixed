"""Playwright driver for Tamil Nilam (GI Viewer) 3-step New User registration modal (#registerModal)."""
import base64
import re
import time

from core.errors import FetchError

from ..browser.click_text import _click_text
from ..browser.debug import _debug
from ..browser.ensure_browser import _ensure_browser
from ..browser.wait_text import _wait_text
from ..config import VIEWER_URL
from ..state import S
from .captcha_image import _wait_captcha_drawn

_STEP_ACTIVE_JS = """(step) => {
  const el = document.querySelector(`.form-step[data-step="${step}"]`);
  return !!(el && el.classList.contains('active'));
}"""

_STEP_ERROR_JS = """(step) => {
  const box = document.getElementById(`step${step}Error`);
  if (box && !box.classList.contains('d-none')) {
    const txt = (box.innerText || '').trim();
    if (txt) return txt;
  }
  const active = document.querySelector(`.form-step[data-step="${step}"]`);
  if (active) {
    const fb = [...active.querySelectorAll('.invalid-feedback')]
      .map(n => (n.innerText || '').trim())
      .filter(Boolean);
    if (fb.length) return fb.join('; ');
  }
  return '';
}"""

_REG_MODAL_OPEN_JS = """() => {
  const m = document.getElementById('registerModal');
  return !!(m && (m.classList.contains('show') || getComputedStyle(m).display !== 'none'));
}"""


def _reg_captcha_image(page) -> str:
    if not _wait_captcha_drawn(page, "#regCaptchaImage", timeout=10000):
        try:
            ref = page.locator("#regRefreshCaptcha").first
            if ref.count() and ref.is_visible():
                ref.click(timeout=2000)
                page.wait_for_timeout(400)
                _wait_captcha_drawn(page, "#regCaptchaImage", timeout=8000)
        except Exception:
            pass
    canvas = page.locator("#regCaptchaImage").first
    try:
        canvas.wait_for(state="visible", timeout=8000)
        page.wait_for_timeout(200)
        return "data:image/png;base64," + base64.b64encode(canvas.screenshot(timeout=8000)).decode()
    except Exception:
        raise FetchError(f"Could not capture the registration captcha image. Debug: {_debug('reg_captcha')}", 502)


def _ensure_reg_modal(page) -> None:
    if not page.evaluate(_REG_MODAL_OPEN_JS):
        raise FetchError("Registration session expired. Please click Start Registration again.", 400)


def _open_register_modal(page) -> None:
    page.goto(VIEWER_URL, timeout=60000, wait_until="domcontentloaded")
    if not _wait_text(page, "New User", 7000):
        for t in ("Login", "Sign in", "Launch Viewer"):
            if _click_text(page, t, exact=False, timeout=4000):
                break
        _wait_text(page, "New User", 8000)
    clicked = False
    for sel in ("#registerLink", "#publicRegistration"):
        loc = page.locator(sel).first
        try:
            if loc.count() and loc.is_visible():
                loc.click(timeout=4000)
                clicked = True
                break
        except Exception:
            pass
    if not clicked:
        _click_text(page, "New User", timeout=5000)
    try:
        page.wait_for_function(_REG_MODAL_OPEN_JS, timeout=8000)
        page.locator("#regCaptchaImage").first.wait_for(state="visible", timeout=8000)
    except Exception:
        raise FetchError(f"The Tamil Nilam registration dialog did not open. Debug: {_debug('no_register_modal')}", 502)


def start_register() -> dict:
    page = _ensure_browser()
    if S.get("logged_in"):
        S["logged_in"] = False
    try:
        _open_register_modal(page)
    except Exception as e:
        msg = str(e).lower()
        if "closed" not in msg and "target" not in msg:
            raise
        from ..browser.close import _close
        _close()
        page = _ensure_browser()
        _open_register_modal(page)
    S["last_used"] = time.time()
    return {"status": "captcha", "step": 1, "captcha_image_base64": _reg_captcha_image(page)}


def refresh_register_captcha() -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    ref = page.locator("#regRefreshCaptcha").first
    try:
        ref.click(timeout=4000)
        page.wait_for_timeout(500)
    except Exception:
        raise FetchError("Could not refresh the registration captcha.", 502)
    S["last_used"] = time.time()
    return {"status": "captcha", "captcha_image_base64": _reg_captcha_image(page)}


def _fill_and_trigger(page, selector: str, value: str) -> None:
    loc = page.locator(selector).first
    loc.fill(value)
    try:
        loc.dispatch_event("input")
        loc.dispatch_event("blur")
    except Exception:
        pass


def _select_radio(page, name: str, value: str) -> None:
    """Click the hidden radio pill's enclosing label so TNGIS registers selection cleanly."""
    ok = page.evaluate(
        """([name, value]) => {
          const inp = document.querySelector(`#registerModal input[name="${name}"][value="${value}"]`);
          if (!inp) return false;
          const lbl = inp.closest('label');
          if (lbl) lbl.click();
          if (!inp.checked) {
            inp.checked = true;
            inp.dispatchEvent(new Event('change', { bubbles: true }));
          }
          return true;
        }""",
        [name, value],
    )
    if not ok:
        raise ValueError(f"Missing radio option {name}={value}")


def submit_register_step1(payload: dict) -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    title = (payload.get("title") or "").strip()
    full_name = (payload.get("full_name") or "").strip()
    dob = (payload.get("dob") or "").strip()
    relation = (payload.get("relation_type") or "").strip()
    guardian = (payload.get("guardian_name") or "").strip()
    gender = (payload.get("gender") or "").strip().lower()
    captcha_text = (payload.get("captcha_text") or "").strip()

    if not all([title, full_name, dob, relation, guardian, gender, captcha_text]):
        raise FetchError("Complete all Personal Details fields and enter the captcha.", 400)

    try:
        page.locator("#regTitle").select_option(title)
        page.locator("#regTitle").dispatch_event("change")
        _fill_and_trigger(page, "#regFullName", full_name)
        page.locator("#regDob").fill(dob)
        page.locator("#regDob").dispatch_event("change")
        _select_radio(page, "relation", relation)
        _fill_and_trigger(page, "#regGuardian", guardian)
        _select_radio(page, "gender", gender)
        _fill_and_trigger(page, "#regCaptchaInput", captcha_text)
    except Exception as e:
        raise FetchError(f"Could not fill Step 1 fields: {e}", 502)

    page.locator("#btnNextStep1").click(timeout=5000)
    for _ in range(60):
        page.wait_for_timeout(250)
        if page.evaluate(_STEP_ACTIVE_JS, 2):
            S["last_used"] = time.time()
            return {"status": "step2"}
        err = page.evaluate(_STEP_ERROR_JS, 1)
        if err:
            page.wait_for_timeout(400)
            return {"status": "error", "message": err, "captcha_image_base64": _reg_captcha_image(page)}
    return {"status": "error", "message": "Timed out waiting for Step 2.", "captcha_image_base64": _reg_captcha_image(page)}


def submit_register_step2(payload: dict) -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    country = (payload.get("country") or "India").strip()
    plot_door_no = (payload.get("plot_door_no") or "").strip()
    building_street = (payload.get("building_street") or "").strip()
    address_1 = (payload.get("address_1") or "").strip()
    address_2 = (payload.get("address_2") or "").strip()
    area = (payload.get("area") or "").strip()
    locality = (payload.get("locality") or "").strip()

    if not plot_door_no or not building_street or not address_1:
        raise FetchError("Plot/Door No, Building/Street, and Address 1 are required.", 400)

    try:
        if country:
            page.locator("#regCountry").select_option(country)
            page.locator("#regCountry").dispatch_event("change")
        _fill_and_trigger(page, "#regPlot", plot_door_no)
        _fill_and_trigger(page, "#regBuilding", building_street)
        _fill_and_trigger(page, "#regAddress1", address_1)
        _fill_and_trigger(page, "#regAddress2", address_2)
        _fill_and_trigger(page, "#regArea", area)
        _fill_and_trigger(page, "#regLocality", locality)
    except Exception as e:
        raise FetchError(f"Could not fill Address Details: {e}", 502)

    page.locator("#btnNextStep2").click(timeout=5000)
    for _ in range(60):
        page.wait_for_timeout(250)
        if page.evaluate(_STEP_ACTIVE_JS, 3):
            S["last_used"] = time.time()
            return {"status": "step3"}
        err = page.evaluate(_STEP_ERROR_JS, 2)
        if err:
            return {"status": "error", "message": err}
    return {"status": "error", "message": "Timed out waiting for Account Details (Step 3)."}


def register_back() -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    btn = page.locator("#registerModal .form-step.active .btn-prev").first
    if btn.count() and btn.is_visible():
        btn.click(timeout=4000)
        page.wait_for_timeout(250)
    step = 1 if page.evaluate(_STEP_ACTIVE_JS, 1) else 2
    out = {"status": f"step{step}", "step": step}
    if step == 1:
        out["captcha_image_base64"] = _reg_captcha_image(page)
    return out


def send_register_otp(mobile: str) -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    mob = (mobile or "").strip()
    if not re.fullmatch(r"[6-9]\d{9}", mob):
        raise FetchError("Enter a valid 10-digit Indian mobile number (starting with 6–9).", 400)

    _fill_and_trigger(page, "#regMobile", mob)
    page.wait_for_timeout(400)
    err = page.evaluate(_STEP_ERROR_JS, 3)
    if err and "already registered" in err.lower():
        return {"status": "error", "message": err}

    page.locator("#registerModal .verify-btn[data-type='mobile']").first.click(timeout=5000)
    for _ in range(60):
        page.wait_for_timeout(250)
        otp_open = page.evaluate("() => document.getElementById('otpModal')?.classList.contains('show') || false")
        if otp_open:
            label = page.locator("#otpLabel").inner_text() or f"Enter OTP sent to {mob}"
            S["last_used"] = time.time()
            return {"status": "otp_sent", "message": label}
        err = page.evaluate(_STEP_ERROR_JS, 3)
        if err:
            return {"status": "error", "message": err}
    return {"status": "error", "message": "Timed out waiting for OTP popup."}


def verify_register_otp(otp: str) -> dict:
    page = _ensure_browser()
    code = (otp or "").strip()
    if not re.fullmatch(r"\d{6}", code):
        raise FetchError("Enter the 6-digit OTP.", 400)

    boxes = page.locator("#otpModal .otp-box input")
    if boxes.count() < 6:
        raise FetchError("OTP prompt is not open on the portal.", 400)
    for i, ch in enumerate(code):
        boxes.nth(i).fill(ch)

    S["dialogs"] = []
    page.locator("#submitOtp").click(timeout=5000)
    for _ in range(60):
        page.wait_for_timeout(250)
        if S.get("dialogs"):
            return {"status": "error", "message": S["dialogs"][-1]}
        otp_open = page.evaluate("() => document.getElementById('otpModal')?.classList.contains('show') || false")
        verified = page.evaluate("() => !!document.querySelector('#registerModal .verify-status.active')")
        if not otp_open and verified:
            S["last_used"] = time.time()
            return {"status": "verified"}
    return {"status": "error", "message": "Could not verify OTP."}


def complete_register(payload: dict) -> dict:
    page = _ensure_browser()
    _ensure_reg_modal(page)
    mobile = (payload.get("mobile") or "").strip()
    email = (payload.get("email") or "").strip()
    password = payload.get("password") or ""

    if not re.fullmatch(r"[6-9]\d{9}", mobile):
        raise FetchError("Enter a valid 10-digit mobile number.", 400)
    if not email:
        raise FetchError("Enter your email address.", 400)
    if not password:
        raise FetchError("Enter a password.", 400)

    try:
        cur_mob = (page.locator("#regMobile").input_value() or "").strip()
        if cur_mob != mobile:
            _fill_and_trigger(page, "#regMobile", mobile)
        _fill_and_trigger(page, "#regEmail", email)
        _fill_and_trigger(page, "#regEmailConfirm", email)
        _fill_and_trigger(page, "#regPassword", password)
        _fill_and_trigger(page, "#regPasswordConfirm", password)
        page.wait_for_timeout(500)
    except Exception as e:
        raise FetchError(f"Could not fill account fields: {e}", 502)

    S["dialogs"] = []
    page.locator("#btnComplete").click(timeout=5000)
    for _ in range(80):
        page.wait_for_timeout(250)
        if page.evaluate(_STEP_ACTIVE_JS, 5):
            S["creds"] = (mobile, password)
            S["form_at"] = 0.0
            S["last_used"] = time.time()
            return {"status": "registered", "mobile": mobile}
        if S.get("dialogs"):
            return {"status": "error", "message": S["dialogs"][-1]}
        err = page.evaluate(_STEP_ERROR_JS, 3)
        if err:
            return {"status": "error", "message": err}
    return {"status": "error", "message": "Registration timed out. Check your fields and try again."}
