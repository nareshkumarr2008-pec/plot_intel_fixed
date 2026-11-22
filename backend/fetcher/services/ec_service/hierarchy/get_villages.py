import json
import os

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..form.wait_for_cascade import _wait_for_cascade
from ..portal.open_portal import _open_portal
from ..portal_selectors import (
    DISTRICT_SELECT, EC_LINK_TEXT, SRO_SELECT, VILLAGE_SELECT, ZONE_SELECT,
)
from .village_cache_path import _village_cache_path


def get_villages(zone_value: str, district_value: str, sro_value: str) -> list[dict]:
    cache_path = _village_cache_path(zone_value, district_value, sro_value)
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_context().new_page()
            _open_portal(page, "get_villages")

            try:
                page.locator("#MobileAppModal").get_by_text("×").click(timeout=3000)
            except PlaywrightTimeoutError:
                pass

            page.locator("a").filter(has_text=EC_LINK_TEXT).click()

            zone_select = page.locator(ZONE_SELECT)
            district_select = page.locator(DISTRICT_SELECT)
            sro_select = page.locator(SRO_SELECT)
            village_select = page.locator(VILLAGE_SELECT)

            prev = district_select.locator("option").count()
            zone_select.select_option(zone_value)
            _wait_for_cascade(page, district_select, prev)

            prev = sro_select.locator("option").count()
            district_select.select_option(district_value)
            _wait_for_cascade(page, sro_select, prev)

            prev = village_select.locator("option").count()
            sro_select.select_option(sro_value)
            _wait_for_cascade(page, village_select, prev)

            villages = [
                {"value": o.get_attribute("value"), "label": o.inner_text().strip()}
                for o in village_select.locator("option").all()
                if (o.get_attribute("value") or "") and "select" not in o.inner_text().strip().lower()
            ]
            browser.close()
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed to fetch villages: {e}", 502)

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(villages, f, ensure_ascii=False)
    return villages
