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


_PORTAL_ALERT_JS = r"""() => {
  const ignore = /click on the below icons|click on the map|loading\.\.\./i;
  const errRe = /no\s+(?:sub\s*divisions?|records?|data|patta|fmb|sketch|details?|documents?|areg|a-?reg|information|encumbrance)\s+found|not\s+(?:allowed|available|found)|unable\s+to|could\s+not|invalid|unauthori[sz]ed|forbidden/i;
  let best = '';
  const consider = (el) => {
    if (!el) return;
    if (el.offsetParent === null && getComputedStyle(el).position !== 'fixed') return;
    const t = (el.innerText || '').replace(/\s+/g, ' ').trim();
    if (!t || t.length > 400 || ignore.test(t)) return;
    if (!best || t.length < best.length) best = t;
  };
  for (const el of document.querySelectorAll('.alert, .alert-danger, .alert-warning, [role="alert"], .swal2-html-container, .toast-body, .toast-message')) {
    consider(el);
  }
  if (best) return best;
  for (const el of document.querySelectorAll('#info div, #info p, #info span, div, p, span, td')) {
    const t = (el.innerText || '').replace(/\s+/g, ' ').trim();
    if (!t || t.length > 300 || ignore.test(t) || !errRe.test(t)) continue;
    consider(el);
  }
  return best;
}"""


def _portal_alert_message(page) -> str:
    try:
        msg = page.evaluate(_PORTAL_ALERT_JS)
        return str(msg).strip() if isinstance(msg, str) else ""
    except Exception:
        return ""


def _no_record_message(page) -> str:
    return _portal_alert_message(page)


def _wait_patta_panel(page) -> tuple[str, str]:
    """Wait for Patta details to open or for TNGIS to report an alert / error banner."""
    for _ in range(40):
        msg = _portal_alert_message(page)
        if msg:
            return ("no_record", msg)
        if _wait_text(page, "Ownership Details", 250):
            return ("ready", "")
        msg = _portal_alert_message(page)
        if msg:
            return ("no_record", msg)
        if _wait_text(page, "Patta View", 150):
            return ("ready", "")
    msg = _portal_alert_message(page)
    if msg:
        return ("no_record", msg)
    return ("missing", "")


def _read_patta(page, out, fetch_ownership=True, fetch_land_details=True, fetch_patta_pdf=True):
    """Step 2: Patta: Ownership Details / Land Details / Patta View."""
    patta_opened = False
    # The GI Viewer renders Patta as an icon/tab whose accessible name is broader (Patta / Chitta - A-Reg).
    # Prefer the stable tab id, then fall back to text/label matching.
    for sel in ("#profile-tab", "[id*='profile-tab' i]", "[title*='Patta' i]", "[aria-label*='Patta' i]", "[onclick*='openAregInfo' i]"):
        try:
            loc = page.locator(sel)
            if loc.count():
                el = loc.first
                if el.is_visible():
                    el.click(timeout=8000)
                    patta_opened = True
                    break
        except Exception:
            pass
    if not patta_opened:
        patta_opened = _click_text(page, "Patta", exact=True)

    kind, msg = _wait_patta_panel(page) if patta_opened else ("missing", "")
    if kind == "ready":
        page.wait_for_timeout(800)
        if fetch_ownership:
            _click_text(page, "Ownership Details", exact=True)        # the tab may still show the previous plot
            page.wait_for_timeout(1200)
            out["owners"] = _visible_table(page)[:50]
        if fetch_land_details and _click_text(page, "Land Details", exact=True):
            page.wait_for_timeout(1500)
            out["land_details_text"] = _panel_text(page, "Land Details")[:4000]
            out["land_details_rows"] = _visible_table(page)
        if fetch_patta_pdf:
            capture_on()
            try:
                patta_view_clicked = _click_text(page, "Patta View", exact=True)
                if not patta_view_clicked:
                    patta_view_clicked = _click_text(page, "View Patta", exact=False)
                if not patta_view_clicked:
                    patta_view_clicked = _click_text(page, "Patta", exact=False)
                if patta_view_clicked:
                    wait_for_capture(page, 6000)            # wait for PDF/image download before screenshot fallback
                    out["patta_view"] = _save_view(page, "patta")
            finally:
                capture_off()
        if not out.get("owners") and not out.get("land_details_rows") and not out.get("patta_view"):
            alert_msg = _portal_alert_message(page)
            if alert_msg:
                out["patta_status"] = "not_found"
                out["patta_error"] = alert_msg
        _close_submodals(page)
    elif kind == "no_record":
        out["patta_status"] = "not_found"
        out["patta_error"] = msg
        _close_submodals(page)
    else:
        alert_msg = _portal_alert_message(page)
        out["patta_error"] = alert_msg or f"The Patta icon or Ownership Details was not found in the GI Viewer. Debug: {_debug('no_patta')}"
