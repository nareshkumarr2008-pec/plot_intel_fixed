from datetime import date
import re

from .page_text import _body_text
from .parse_portal_date import _parse_portal_date
from .patterns import _AVAIL_RE

_OK_RE = re.compile(r"^\s*ok\s*$", re.I)
_APPLY_FROM_RE = re.compile(
    r"Please\s+apply\s+EC\s+from\s+(\d{1,2}-[A-Za-z]{3}-\d{4})\b[^.\n]*available",
    re.I,
)


def _dismiss_ok(page) -> None:
    try:
        page.get_by_role("button", name=_OK_RE).first.click(timeout=3000)
    except Exception:
        try:
            page.get_by_text(_OK_RE).first.click(timeout=2000)
        except Exception:
            page.keyboard.press("Enter")


def _read_availability_popup(page, text: str | None = None):
    """(from, to) of a TNREGINET data-availability notice, pressing its Ok; else None."""
    body = _body_text(page) if text is None else text
    m = _AVAIL_RE.search(body)
    if m:
        try:
            a, b = _parse_portal_date(m.group(3)), _parse_portal_date(m.group(4))
        except ValueError:
            return None
        print(f"[ec] TNREGINET data for {m.group(1)} ({m.group(2)} SRO): {a} to {b}", flush=True)
        _dismiss_ok(page)
        page.wait_for_timeout(600)
        return a, b
    m2 = _APPLY_FROM_RE.search(body)
    if m2:
        try:
            a = _parse_portal_date(m2.group(1))
        except ValueError:
            return None
        b = max(a, date.today())
        print(f"[ec] TNREGINET digital data available from {a} onwards", flush=True)
        _dismiss_ok(page)
        page.wait_for_timeout(600)
        return a, b
    return None
