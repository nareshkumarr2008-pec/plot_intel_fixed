import re
import time

from core.errors import FetchError

from ..browser.ensure_browser import _ensure_browser
from ..files.status_info import _status
from ..state import S
from ..viewer.open_viewer import _open_viewer
from .js import _LOGGED_IN_JS
from .safe_captcha import _safe_captcha
from .visible_message import _visible_message


_SUBMIT_JS = r"""() => {
  // the "Login →" button INSIDE the login form (next to the captcha), not the header's "Login" button
  const input = [...document.querySelectorAll('input')].find(i => /captcha/i.test(i.placeholder || '') && i.offsetParent !== null);
  let el = input;
  for (let up = 0; up < 8 && el; up++) {
    el = el.parentElement; if (!el) break;
    const b = [...el.querySelectorAll('button, input[type=submit], a')].find(x => /log\s*in/i.test(x.innerText || x.value || '') && x.offsetParent !== null);
    if (b) { b.setAttribute('data-pc-submit', '1'); return true; }
  }
  return false;
}"""


def submit_login(captcha_text):
    page = _ensure_browser()
    if not captcha_text.strip():
        raise FetchError("Type the captcha.", 400)
    box = page.get_by_placeholder(re.compile(r"captcha", re.I)).first
    box.fill(captcha_text.strip())
    S["dialogs"] = []
    if page.evaluate(_SUBMIT_JS):
        page.locator("[data-pc-submit='1']").first.click()
    else:
        box.press("Enter")                              # no button found next to the captcha: submit the form
    # Logged in only when the login form (password + captcha) has stayed gone for ~2 s,
    # or the page shows a logout / profile link. A quick redraw of the form is not a login.
    gone = 0
    for _ in range(40):                                 # up to ~20 s
        page.wait_for_timeout(500)
        msg = _visible_message(page)
        if msg and re.search(r"invalid|incorrect|wrong|failed|not\s+match|error|expired", msg, re.I):
            print(f"[tngis] login refused: {msg!r}", flush=True)
            return {"status": "login_failed", "message": f"GI Viewer says: {msg}", "captcha_image_base64": _safe_captcha(page)}
        st = page.evaluate(_LOGGED_IN_JS)
        gone = gone + 1 if not (st["cap"] or st["pass"]) else 0
        if st["out"] and not st["cap"] or gone >= 4:
            S.update(logged_in=True, login_at=time.time())
            print("[tngis] logged in (login form closed)", flush=True)
            _open_viewer(page)
            return {"status": "logged_in", **_status()}
    print("[tngis] login form still showing after 20 s", flush=True)
    return {"status": "login_failed", "message": "The GI Viewer login did not go through (wrong captcha, or wrong mobile / password in fetcher/.env). Type the new captcha.",
            "captcha_image_base64": _safe_captcha(page)}
