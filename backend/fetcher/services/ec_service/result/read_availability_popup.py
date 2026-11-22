import re

from .parse_portal_date import _parse_portal_date
from .patterns import _AVAIL_RE


def _read_availability_popup(page):
    """If TNREGINET shows 'Data Availability Period for Village X ... From A To B',
    read the two dates, press Ok, and return (A, B). Otherwise return None."""
    try:
        text = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return None
    m = _AVAIL_RE.search(text)
    if not m:
        return None
    try:
        a, b = _parse_portal_date(m.group(3)), _parse_portal_date(m.group(4))
    except ValueError:
        return None
    print(f"[ec] TNREGINET data for {m.group(1)} ({m.group(2)} SRO): {a} to {b}", flush=True)
    try:
        page.get_by_role("button", name=re.compile(r"^\s*ok\s*$", re.I)).first.click(timeout=3000)
    except Exception:
        try:
            page.get_by_text(re.compile(r"^\s*ok\s*$", re.I)).first.click(timeout=2000)
        except Exception:
            page.keyboard.press("Enter")
    page.wait_for_timeout(600)
    return a, b
