from ..browser.capture import capture_off, capture_on, wait_for_capture
from ..browser.click_text import _click_text
from ..browser.debug import _debug
from ..browser.wait_text import _wait_text
from ..files.save_view import _save_view
from ..parse.panel_text import _panel_text
from ..parse.visible_table import _visible_table


def _close_submodals(page):
    """Close preview/SweetAlert overlays via DOM click without closing the main Land Parcel panel."""
    try:
        page.evaluate("""() => {
          document.querySelectorAll('.swal2-container button.swal2-close, .swal2-container button.swal2-confirm').forEach(b => b.click());
          document.querySelectorAll('.modal.show').forEach(m => {
            if (!m.querySelector('#info-close, #nex-tab')) {
              const btn = m.querySelector('.btn-close, [data-bs-dismiss="modal"], button.close');
              if (btn) btn.click();
            }
          });
        }""")
    except Exception:
        pass


def _read_patta(page, out):
    """Step 2: Patta: Ownership Details / Land Details / Patta View."""
    if _click_text(page, "Patta", exact=True) and _wait_text(page, "Ownership Details", 15000):
        page.wait_for_timeout(800)
        _click_text(page, "Ownership Details", exact=True)        # the tab may still show the previous plot
        page.wait_for_timeout(1200)
        out["owners"] = _visible_table(page)[:50]
        if _click_text(page, "Land Details", exact=True):
            page.wait_for_timeout(1500)
            out["land_details_text"] = _panel_text(page, "Land Details")[:4000]
            out["land_details_rows"] = _visible_table(page)
        capture_on()
        try:
            if _click_text(page, "Patta View", exact=True):
                wait_for_capture(page, 6000)            # wait for PDF/image download before screenshot fallback
                out["patta_view"] = _save_view(page, "patta")
        finally:
            capture_off()
        _close_submodals(page)
    else:
        out["patta_error"] = f"The Patta icon or Ownership Details was not found in the GI Viewer. Debug: {_debug('no_patta')}"
