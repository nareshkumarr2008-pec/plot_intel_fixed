import re

from ..browser.capture import capture_off, capture_on
from ..browser.click_text import _click_text
from ..browser.debug import _debug
from ..files.save_view import _save_view
from ..parse.visible_lines import _visible_lines
from .read_patta import _close_submodals, _portal_alert_message
from ..state import S


def _click_gvalue(page) -> bool:
    """Click the G-Value tab/button by label or known GI Viewer selector."""
    _close_submodals(page)
    if _click_text(page, "G-Value", exact=True) or _click_text(page, "Guideline", exact=False):
        return True
    for sel in ("#nex-tab", "button[onclick*='openIGRInfo']", "button[title='Guideline Value']"):
        try:
            loc = page.locator(sel).first
            if loc.is_visible():
                loc.scroll_into_view_if_needed(timeout=2000)
                loc.click(timeout=5000)
                return True
        except Exception:
            continue
    return False


def _igr_panel_text(page) -> str:
    """Read visible text from #igr-card-content inside the GI Viewer Guideline panel, if shown."""
    try:
        return page.evaluate("""() => {
          const p = document.querySelector('#igr-info-panel');
          if (!p || p.offsetParent === null) return '';
          const c = document.querySelector('#igr-card-content');
          return ((c && c.innerText) || '').trim();
        }""") or ""
    except Exception:
        return ""


def _read_gvalue(page, out):
    """Step 4: the text that appears after clicking G-Value, and any PDF or image it opens."""
    before = set(_visible_lines(page))
    capture_on()
    try:
        _gvalue_steps(page, out, before)
    finally:
        capture_off()


def _gvalue_steps(page, out, before):
    if _click_gvalue(page):
        new = []
        igr_text = ""
        for _ in range(20):
            page.wait_for_timeout(500)
            igr_text = _igr_panel_text(page)
            new = [l for l in _visible_lines(page) if l not in before]
            if (igr_text and "loading" not in igr_text.lower()) or (any(re.search(r"\d", l) for l in new) and len(new) >= 2):
                page.wait_for_timeout(1000)               # let the rest of the table fill
                igr_text = _igr_panel_text(page)
                new = [l for l in _visible_lines(page) if l not in before]
                break
        out["guideline_text"] = (igr_text or "\n".join(new))[:1500]
        if S["captured"]:
            out["guideline_file"] = _save_view(page, "gvalue")
        print(f"[tngis] G-Value: {len(new)} new line(s) on screen{' + a file' if out.get('guideline_file') else ''}; "
              f"first: {(igr_text.splitlines()[:4] if igr_text else new[:4])!r}", flush=True)
        if not out["guideline_text"] and not out.get("guideline_file"):
            out["guideline_error"] = _portal_alert_message(page) or f"The GI Viewer's G-Value showed nothing readable. Debug: {_debug('gvalue')}"
    else:
        print("[tngis] G-Value icon not found", flush=True)
        out["guideline_error"] = "The G-Value icon was not found in the GI Viewer."
