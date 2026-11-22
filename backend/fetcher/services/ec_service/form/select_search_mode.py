from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..portal_selectors import SEARCH_MODE_RADIO


def _select_search_mode(page, search_mode: str) -> None:
    radio_selector = SEARCH_MODE_RADIO.get(search_mode)
    if not radio_selector:
        raise FetchError(
            f"Invalid search_mode '{search_mode}' - expected one of {sorted(SEARCH_MODE_RADIO)}", 400
        )
    page.locator(radio_selector).click(timeout=15000)

    # Clicking this radio triggers TNREGINET's own async reload of the whole
    # search form section (confirmed live via network capture - a POST like
    # actionVal=openDocSearchYearWise that reloads divId=searchComponentSection
    # with every field reset). If we proceed to fill the form before that
    # reload lands, it silently replaces the section underneath us - wiping
    # out whatever we just selected and orphaning the Zone/District cascade
    # that was already in flight. That race, not TNREGINET being slow or
    # blocking us, was the actual cause of the District dropdown never
    # appearing to update. Waiting for the page to go network-idle here
    # (rather than for one specific named request) covers whichever reload
    # each of the three search modes happens to trigger.
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeoutError:
        pass
