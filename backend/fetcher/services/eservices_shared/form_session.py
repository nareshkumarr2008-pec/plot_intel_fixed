"""Open an eservices.tn.gov.in form in a session browser and keep the portal's pop-up messages."""
import re
from typing import Callable

from core.browser import goto_with_retry, open_session_browser
from core.config import BROWSER_UA, ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from .be_gentle import be_gentle
from .browser import launch_browser, set_window_state
from .constants import ESERVICES_URL
from .open_form import check_portal_maintenance, open_form
from .send_otp import send_otp
from .swal import read_and_dismiss_swal

OTP_CONFIRMED_RE = re.compile(r"verified|success", re.I)
# eservices.tn.gov.in A-Register has a leftover debug alert("landtype== R") on Submit/radio change.
_BENIGN_DIALOG_RE = re.compile(r"^\s*landtype\s*==\s*[A-Z]*\s*$", re.I)


def dialog_recorder(dialogs: list, tag: str) -> Callable:
    """A 'dialog' handler that keeps the portal's alert text and dismisses the alert."""
    def on_dialog(dialog) -> None:
        try:
            msg = dialog.message or ""
            if _BENIGN_DIALOG_RE.match(msg):
                print(f"[{tag}] ignoring debug dialog: {msg!r}", flush=True)
            else:
                dialogs.append(msg)
                print(f"[{tag}] portal dialog: {msg!r}", flush=True)
        finally:
            dialog.dismiss()
    return on_dialog


def open_eservices_form(
    state: dict,
    link_text: str,
    tag: str,
    on_response: Callable | None = None,
    headless: bool | None = None,
    start_minimized: bool = False,
):
    """Launch the session browser, open the eservices form behind link_text and return its page."""
    use_headless = PLAYWRIGHT_HEADLESS if headless is None else headless
    open_session_browser(state, lambda pw: launch_browser(pw, use_headless),
                         ignore_https_errors=ESERVICES_IGNORE_TLS, user_agent=BROWSER_UA)
    context, page = state["context"], state["page"]
    if not use_headless and start_minimized:
        set_window_state(page, "minimized")
    be_gentle(context)
    if on_response is not None:
        context.on("response", on_response)
    on_dialog = dialog_recorder(state.setdefault("dialogs", []), tag)
    page.on("dialog", on_dialog)
    try:
        resp = goto_with_retry(page, ESERVICES_URL, timeout=45000, attempts=2, tag=tag)
        status = resp.status if resp is not None else 0
    except Exception as e:
        if "ERR_HTTP_RESPONSE_CODE_FAILURE" in str(e) or "403" in str(e):
            raise FetchError(
                "eservices.tn.gov.in refused the connection (HTTP 403 / access denied). "
                "The portal is temporarily blocking requests from this IP or under maintenance; try again later.",
                503,
            )
        raise FetchError(f"Could not reach eservices.tn.gov.in: {e}", 502)
    if status == 429:
        from .rate_state import RATE_LIMIT_MSG
        raise FetchError(RATE_LIMIT_MSG, 503)
    if status >= 400:
        raise FetchError(
            f"eservices.tn.gov.in returned HTTP {status}. The portal is temporarily blocking requests or unavailable; try again later.",
            503,
        )
    check_portal_maintenance(page)
    form = open_form(context, page, link_text)
    if form is not page:
        form.on("dialog", on_dialog)
        if not use_headless and start_minimized:
            set_window_state(form, "minimized")
    state["page"] = form
    return form


def request_otp(state: dict, mobile_no: str) -> dict:
    """Press Get OTP on the open form; the step behind each flow's /send-otp route."""
    try:
        note = send_otp(state["page"], mobile_no, state.setdefault("dialogs", []))
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"eservices.tn.gov.in: could not request the OTP: {e}", 500)
    return {"status": "otp_sent", **note}


def confirm_otp(page, otp_text: str, dialogs: list) -> str:
    """Type the OTP, press Verify/Confirm OTP and return the portal's reply ('' when silent in ~15 s)."""
    otp_box = page.locator("#otp, input[name='otpno'], input[placeholder*='OTP' i]").first
    otp_box.fill(otp_text)
    seen = len(dialogs)
    btn = page.locator("#verifyotp").first
    if not btn.count():
        btn = page.get_by_role("button", name=re.compile(r"(Confirm|Verify)\s*OTP", re.I)).first
    btn.click()
    for _ in range(30):
        page.wait_for_timeout(500)
        if len(dialogs) > seen:
            return dialogs[-1]
        swal = read_and_dismiss_swal(page)
        if swal:
            return swal
    return ""
