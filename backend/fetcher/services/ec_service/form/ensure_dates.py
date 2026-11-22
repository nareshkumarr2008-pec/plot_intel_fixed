from datetime import date

from core.errors import FetchError

from ..portal_selectors import END_DATE_INPUT, START_DATE_INPUT
from .pick_date import _pick_date


def _ensure_dates(page, start_date: date, end_date: date) -> None:
    """Make sure both EC dates are still filled; re-fill any that were cleared.
    If TNREGINET refuses today's date as End Date, fall back to yesterday."""
    from datetime import timedelta
    def shown(sel):
        try:
            return page.locator(sel).input_value(timeout=3000).strip()
        except Exception:
            return ""
    if not shown(START_DATE_INPUT):
        _pick_date(page, START_DATE_INPUT, start_date)
    if not shown(END_DATE_INPUT):
        try:
            _pick_date(page, END_DATE_INPUT, end_date)
        except FetchError:
            _pick_date(page, END_DATE_INPUT, end_date - timedelta(days=1))
    print(f"[ec] dates on form: {shown(START_DATE_INPUT)} -> {shown(END_DATE_INPUT)}", flush=True)
