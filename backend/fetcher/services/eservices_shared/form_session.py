"""Open an eservices.tn.gov.in form in a session browser and keep the portal's pop-up messages."""
import re
from typing import Callable

from core.browser import open_session_browser
from core.config import BROWSER_UA, ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from .be_gentle import be_gentle
from .browser import launch_browser
from .constants import ESERVICES_URL
from .open_form import open_form
from .send_otp import send_otp
from .swal import read_and_dismiss_swal

OTP_CONFIRMED_RE = re.compile(r"verified|success", re.I)
MAINT_RE = re.compile(r"under\s+emergency\s+maintenance|website\s+under\s+maintenance|temporarily\s+unavailable\s+due\s+to", re.I)
BACK_ONLINE_RE = re.compile(r"expected\s+to\s+be\s+back\s+online\s+by\s+([^.\n<]+)", re.I)


def check_portal_maintenance(page) -> None:
    """Fail immediately with HTTP 503 when eservices.tn.gov.in serves its maintenance notice."""
    try:
        text = (page.locator("body").inner_text(timeout=3000) or "").strip()
    except Exception:
        return
    if not MAINT_RE.search(text):
        return
    m = BACK_ONLINE_RE.search(text)
    back = f" (expected back by {m.group(1).strip()})" if m else ""
    raise FetchError(
        f"eservices.tn.gov.in is temporarily unavailable due to emergency maintenance{back}. Try again later.",
        503,
    )


def dialog_recorder(dialogs: list, tag: str) -> Callable:
    """A 'dialog' handler that keeps the portal's alert text and dismisses the alert."""
    def on_dialog(dialog) -> None:
        try:
            dialogs.append(dialog.message)
            print(f"[{tag}] portal dialog: {dialog.message!r}", flush=True)
        finally:
            dialog.dismiss()
    return on_dialog


def open_eservices_form(state: dict, link_text: str, tag: str, on_response: Callable | None = None):
    """Launch the session browser, open the eservices form behind link_text and return its page."""
    open_session_browser(state, lambda pw: launch_browser(pw, PLAYWRIGHT_HEADLESS),
                         ignore_https_errors=ESERVICES_IGNORE_TLS, user_agent=BROWSER_UA)
    context, page = state["context"], state["page"]
    be_gentle(context)
    if on_response is not None:
        context.on("response", on_response)
    on_dialog = dialog_recorder(state.setdefault("dialogs", []), tag)
    page.on("dialog", on_dialog)
    try:
        resp = page.goto(ESERVICES_URL, timeout=60000)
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
