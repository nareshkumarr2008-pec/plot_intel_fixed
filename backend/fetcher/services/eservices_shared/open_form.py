"""open_form: click an eservices entry link and find the #districtCode form."""
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from .constants import DISTRICT_SELECT, FORM_TIMEOUT_MS
from .save_debug import save_debug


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
