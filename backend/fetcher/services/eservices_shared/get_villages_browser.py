"""_get_villages_browser: fetch the village list by driving the form in a browser."""
import json

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from .be_gentle import be_gentle
from .choose_option import choose_option
from .constants import DISTRICT_SELECT, ESERVICES_URL, TALUK_SELECT, VILLAGE_SELECT
from .get_hierarchy import get_hierarchy
from .open_form import open_form
from .options import _options
from .save_debug import save_debug
from .wait_for_options import wait_for_options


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
