from ..browser.capture import capture_off, capture_on, wait_for_capture
from ..browser.click_text import _click_text
from ..files.save_view import _save_view
from .read_patta import _close_submodals, _portal_alert_message


def _read_fmb(page, out):
    """Step 3: FMB. Capture official FMB or report exact GI Viewer error banner verbatim."""
    _close_submodals(page)
    capture_on()
    try:
        opened = False
        for sel in ("#next-tab", "[id*='next-tab' i]", "[title*='FMB Sketch' i]", "[aria-label*='FMB' i]", "[onclick*='openFMBSketchInfo' i]"):
            try:
                loc = page.locator(sel)
                if loc.count():
                    el = loc.first
                    if el.is_visible():
                        el.click(timeout=8000)
                        opened = True
                        break
            except Exception:
                pass
        if not opened:
            opened = _click_text(page, "FMB", exact=True)
        if opened:
            alert_msg = _portal_alert_message(page)
            if not alert_msg and not wait_for_capture(page, 12000):
                for _ in range(24):
                    alert_msg = _portal_alert_message(page)
                    if alert_msg:
                        break
                    loading = page.get_by_text("Loading...", exact=False)
                    if loading.count() == 0 or not loading.first.is_visible():
                        break
                    page.wait_for_timeout(500)
            if alert_msg:
                out["fmb_error"] = alert_msg
                return
            saved = _save_view(page, "fmb")
            if saved:
                out["fmb"] = saved
            else:
                out["fmb_error"] = _portal_alert_message(page) or "The GI Viewer did not finish loading the official FMB sketch. Please retry; no loading-page image was saved."
        else:
            out["fmb_error"] = _portal_alert_message(page) or "The FMB icon was not found in the GI Viewer."
    finally:
        capture_off()
        _close_submodals(page)
