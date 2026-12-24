from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.browser import chromium_launch_args, open_session_browser
from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from ..portal.config import TNREGINET_ORIGIN
from ..portal.open_portal import _open_portal
from ..portal_selectors import EC_LINK_TEXT


def _launch_browser(pw, host: str):
    opts = {"headless": PLAYWRIGHT_HEADLESS, "slow_mo": 0 if PLAYWRIGHT_HEADLESS else 300,
            "args": chromium_launch_args(host)}
    try:
        return pw.chromium.launch(**opts)
    except Exception as first_err:
        print(f"[ec] bundled Chromium unavailable ({str(first_err).splitlines()[0]}); trying installed Chrome", flush=True)
        try:
            return pw.chromium.launch(channel="chrome", **opts)
        except Exception as chrome_err:
            raise FetchError(
                "Could not launch Chromium or Google Chrome for EC search. "
                "Install Google Chrome or run `python -m playwright install chromium`. "
                f"({str(chrome_err).splitlines()[0]})",
                500,
            )


def _open_ec_form(state: dict):
    host = urlparse(TNREGINET_ORIGIN).hostname or "tnreginet.gov.in"
    page = open_session_browser(state, lambda pw: _launch_browser(pw, host))
    try:
        _open_portal(page, "start_search")
        try:
            page.locator("#MobileAppModal").get_by_text("×").click(timeout=4000)
        except PlaywrightTimeoutError:
            pass
        page.locator("a").filter(has_text=EC_LINK_TEXT).click()
    except PlaywrightTimeoutError as e:
        raise FetchError(f"tnreginet.gov.in did not respond in time. Try again. ({e})", 502)
    except Exception as e:
        raise FetchError(f"Could not open the EC search form on tnreginet.gov.in: {e}", 502)
    return page
