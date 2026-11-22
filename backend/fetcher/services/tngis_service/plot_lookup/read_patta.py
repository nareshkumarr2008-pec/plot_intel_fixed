from ..browser.click_text import _click_text
from ..browser.debug import _debug
from ..browser.wait_text import _wait_text
from ..files.save_view import _save_view
from ..parse.panel_text import _panel_text
from ..parse.table_after import _table_after
from ..parse.visible_table import _visible_table


def _read_patta(page, out):
    """Step 2: Patta: Ownership Details / Land Details / Patta View."""
    if _click_text(page, "Patta", exact=True) and _wait_text(page, "Ownership Details", 15000):
        page.wait_for_timeout(800)
        _click_text(page, "Ownership Details", exact=True)        # the tab may still show the last plot's view
        page.wait_for_timeout(1200)
        out["owners"] = _table_after(page, "Ownership Details")
        if _click_text(page, "Land Details", exact=True):
            page.wait_for_timeout(1500)
            out["land_details_text"] = _panel_text(page, "Land Details")[:4000]
            out["land_details_rows"] = _visible_table(page)
        if _click_text(page, "Patta View", exact=True):
            page.wait_for_timeout(2500)
            out["patta_view"] = _save_view(page, "patta")
    else:
        out["patta_error"] = f"Patta icon / Ownership Details not found. Debug: {_debug('no_patta')}"
