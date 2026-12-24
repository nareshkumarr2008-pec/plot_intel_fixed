"""Select a plot inside TNGIS GI Viewer via its Filter (#offcanvasScrolling-right) dropdowns."""
import re

from ..browser.wait_text import _wait_text
from ..parse.panel_text import _panel_text


def _key(s: str) -> str:
    s = re.sub(r"\([^)]*\)", "", str(s or "").lower())
    s = re.sub(r"[^a-z0-9]", "", s)
    for a, b in (("zh", "l"), ("sh", "s"), ("th", "d"), ("dh", "d"), ("aa", "a"), ("ee", "i"), ("oo", "u")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s.replace("p", "b").replace("t", "d").replace("y", "i"))


def _pick_select(page, selector: str, wanted: str, wait_ms: int = 7000, numeric: bool = False) -> str | None:
    """Wait for options on `selector`, then select the best matching value and trigger change."""
    target_w = str(wanted or "").strip()
    if not target_w:
        return None
    base_w = target_w.split("/")[0].strip() if numeric else target_w
    wk = _key(base_w)
    remaining = wait_ms
    opts = []
    while remaining > 0:
        opts = page.evaluate("""(sel) => {
          const el = document.querySelector(sel);
          if (!el) return [];
          return Array.from(el.options || [])
            .filter(o => o.value && !o.disabled && !/^select/i.test((o.textContent || '').trim()))
            .map(o => ({v: o.value, t: (o.textContent || '').trim()}));
        }""", selector) or []
        if opts:
            break
        page.wait_for_timeout(300)
        remaining -= 300
    if not opts:
        return None
    if numeric:
        low_b = base_w.lower()
        pick = next((o for o in opts if o["t"].lower() == low_b or o["v"].lower() == low_b), None)
    else:
        low_w = base_w.lower()
        pick = (
            next((o for o in opts if o["t"].lower() == low_w), None)
            or next((o for o in opts if _key(o["t"]) == wk), None)
            or next((o for o in opts if wk and len(wk) >= 4 and (wk in _key(o["t"]) or _key(o["t"]) in wk)), None)
        )
    if not pick:
        return None
    page.select_option(selector, value=pick["v"])
    page.evaluate("(sel) => { if (window.jQuery) window.jQuery(sel).trigger('change'); }", selector)
    return pick["t"]


def _open_via_filter(page, payload: dict) -> str:
    """Locate a plot by District -> Taluk -> Village -> Survey No inside the GI Viewer Filter panel."""
    district = str(payload.get("district") or "").strip()
    taluk = str(payload.get("taluk") or "").strip()
    village = str(payload.get("village") or "").strip()
    survey_no = str(payload.get("survey_no") or "").strip()
    sub_div = str(payload.get("sub_division") or "").strip()
    if not (district and taluk and village and survey_no) or survey_no == "-":
        return ""
    try:
        opened = page.evaluate("() => !!document.querySelector('#offcanvasScrolling-right.show')")
        if not opened:
            btn = page.locator('button[data-bs-target="#offcanvasScrolling-right"]').first
            if not btn.is_visible():
                return ""
            btn.click(timeout=5000)
            page.wait_for_timeout(400)
        page.evaluate("""() => {
          const r = document.querySelector('input[name="area-type"][value="rural"]');
          if (r && !r.checked) r.click();
        }""")
        if not _pick_select(page, "#district-dropdown", district, wait_ms=5000):
            return ""
        if not _pick_select(page, "#taluk-dropdown", taluk, wait_ms=7000):
            return ""
        if not _pick_select(page, "#village-dropdown", village, wait_ms=7000):
            return ""
        if not _pick_select(page, "#survey-number-dropdown", survey_no, wait_ms=7000, numeric=True):
            return ""
        if sub_div:
            _pick_select(page, "#sub-division-dropdown", sub_div, wait_ms=3000, numeric=True)
        else:
            page.wait_for_timeout(800)
            page.evaluate("""() => {
              const s = document.querySelector('#sub-division-dropdown');
              if (!s) return;
              const o = Array.from(s.options || []).find(x => x.value && !x.disabled && !/^select/i.test(x.textContent || ''));
              if (o) { s.value = o.value; if (window.jQuery) window.jQuery(s).trigger('change'); }
            }""")
        page.evaluate("() => document.querySelector('#offcanvasScrolling-right .btn-close')?.click()")
        page.wait_for_timeout(1800)
        if _wait_text(page, "Land Parcel Information", 2500):
            return _panel_text(page, "Land Parcel Information", ["Survey", "District"])
        box = page.locator("#map").first.bounding_box()
        if box:
            page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            if _wait_text(page, "Land Parcel Information", 9000):
                return _panel_text(page, "Land Parcel Information", ["Survey", "District"])
    except Exception as e:
        print(f"[tngis] filter lookup failed: {e}", flush=True)
    finally:
        try:
            page.evaluate("() => document.querySelector('#offcanvasScrolling-right.show .btn-close')?.click()")
        except Exception:
            pass
    return ""
