import re

from playwright.sync_api import TimeoutError as PWTimeout

from core.errors import FetchError

from ..browser.click_text import _click_text
from ..browser.creds import _creds
from ..browser.debug import _debug
from ..browser.ensure_browser import _ensure_browser
from ..browser.wait_text import _wait_text
from ..config import VIEWER_URL
from ..files.status_info import _status
from ..state import S
from .captcha_image import _captcha_image


def start_login():
    _creds()
    page = _ensure_browser()
    if S["logged_in"]:
        return {"status": "logged_in", **_status()}
    page.goto(VIEWER_URL, timeout=60000, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    # The home page opens an Existing / New User chooser; otherwise the header has a login button.
    if not _wait_text(page, "Existing User", 6000):
        for t in ("Login", "Sign in", "Launch Viewer"):
            if _click_text(page, t, exact=False):
                break
        _wait_text(page, "Existing User", 8000)
    _click_text(page, "Existing User")
    page.wait_for_timeout(800)
    _click_text(page, "Public", exact=True)
    mob, pwd = _creds()
    try:
        page.get_by_placeholder(re.compile(r"Mobile", re.I)).first.fill(mob, timeout=10000)
        page.get_by_placeholder(re.compile(r"Password", re.I)).first.fill(pwd, timeout=5000)
    except PWTimeout:
        raise FetchError(f"The GI Viewer login form did not appear; the site may be slow or changed. "
                         f"Debug: {_debug('no_login_form')}", 502)
    return {"status": "captcha", "captcha_image_base64": _captcha_image(page)}
