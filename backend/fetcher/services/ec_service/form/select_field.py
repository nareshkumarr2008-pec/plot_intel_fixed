from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from .select_by_code_when_ready import _select_by_code_when_ready
from .select_when_ready import _select_when_ready


def _select_field(select_locator, code: str, label: str, timeout: int = 15000) -> None:
    """Fast path: select by the harvested code directly, if we have one.
    Falls back to live label-text matching if no code was sent, or if that
    specific code no longer resolves (e.g. TNREGINET's internal codes moved
    since the last harvest) - never silently fails just because the fast
    path did."""
    if code:
        try:
            _select_by_code_when_ready(select_locator, code, timeout)
            return
        except PlaywrightTimeoutError:
            pass
    _select_when_ready(select_locator, label, timeout)
