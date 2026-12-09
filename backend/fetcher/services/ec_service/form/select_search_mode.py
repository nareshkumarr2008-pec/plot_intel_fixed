from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..portal_selectors import SEARCH_MODE_RADIO
from .wait_not_busy import _wait_not_busy


def _select_search_mode(page, search_mode: str) -> None:
    radio_selector = SEARCH_MODE_RADIO.get(search_mode)
    if not radio_selector:
        raise FetchError(
            f"Invalid search_mode '{search_mode}' - expected one of {sorted(SEARCH_MODE_RADIO)}", 400
        )
    radio = page.locator(radio_selector)
    radio.wait_for(state="visible", timeout=15000)
    _wait_not_busy(page)
    if not radio.is_checked():
        radio.click(timeout=15000)
        # The radio reloads the whole search section; wait before filling.
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except PlaywrightTimeoutError:
            pass
        _wait_not_busy(page)
