from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from ..portal.open_portal import _open_portal
from ..portal_selectors import EC_LINK_TEXT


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
