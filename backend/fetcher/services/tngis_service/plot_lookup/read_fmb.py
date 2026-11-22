from ..browser.click_text import _click_text
from ..files.save_view import _save_view
from ..state import S


def _read_fmb(page, out):
    """Step 3: FMB."""
    S["captured"].clear()
    if _click_text(page, "FMB", exact=True):
        page.wait_for_timeout(4000)
        out["fmb"] = _save_view(page, "fmb")
