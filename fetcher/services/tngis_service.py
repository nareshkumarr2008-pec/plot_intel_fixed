"""Patta, FMB, ULPIN and guideline value from TNGIS "Tamil Nilam – GI Viewer" (tngis.tn.gov.in).

Uses YOUR GI Viewer account (Public login: mobile + password + captcha). PlotChoice drives the
viewer the way a person does – it clicks and reads what the page shows. It does NOT call the
viewer's API directly: those requests are encrypted by the viewer's own page, and recreating
that would mean getting around a protection TNGIS put there.

One login is kept open (its own browser, in one thread) for as long as TNGIS keeps the session,
so each plot after the first needs no captcha and no OTP.

Steps for a plot
  1. centre the viewer's map on the plot's centroid and click it -> "Land Parcel Information"
     (district / taluk / village, ULPIN, survey number, sub-division)
     fallback: the viewer's "Search by Survey" form
  2. Patta icon  -> Ownership Details (table), Land Details, Patta View (saved as an image)
  3. FMB icon    -> sketch (PDF/image response, or a screenshot of what is shown)
  4. G-Value icon-> guideline value text

Selectors are by visible text (labels seen in the viewer: "Existing User", "Public", "Mobile No",
"Password", "Enter captcha", "Login", "Land Parcel Information", "Patta", "Ownership Details",
"Land Details", "Patta View", "FMB", "G-Value"). Anything not found saves a debug screenshot in
fetcher/debug/ and says which step failed. Not yet run against the live viewer.
"""
import base64
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright

from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import a_register_service, eservices_shared

VIEWER_URL = os.environ.get("TNGIS_URL", "https://tngis.tn.gov.in/apps/gi_viewer/index.html")
MAP_URL = os.environ.get("TNGIS_MAP_URL", "https://tngis.tn.gov.in/apps/gi_viewer/map-viewer/index.html")   # seen after login

# The viewer keeps its map object private. This runs before the viewer's own scripts and notes the
# map when it is created (OpenLayers: on its first render; Leaflet: through its init hook), so PlotChoice
# can move the map to the plot – the same as a person panning there. Nothing on the page is changed.
_MAP_HOOK = r"""(() => {
  const hookOl = ol => { try { for (const C of [ol.PluggableMap, ol.Map]) { if (!C || !C.prototype || C.prototype.__pc) continue;
      const P = C.prototype, orig = P.render; P.__pc = 1; P.render = function () { window.__pcOlMap = this; return orig.apply(this, arguments); }; } } catch (e) {} };
  const hookL = L => { try { L.Map.addInitHook(function () { window.__pcLeafletMap = this; }); } catch (e) {} };
  let _ol, _L;
  try { Object.defineProperty(window, 'ol', {configurable: true, get() { return _ol; }, set(v) { _ol = v; hookOl(v); }}); } catch (e) {}
  try { Object.defineProperty(window, 'L', {configurable: true, get() { return _L; }, set(v) { _L = v; hookL(v); }}); } catch (e) {}
  window.__pcHookLate = () => { if (window.ol) hookOl(window.ol); window.dispatchEvent(new Event('resize')); };
})();"""
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "tngis")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

EXEC = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tngis")   # Playwright objects stay in this thread
S: dict = {"pw": None, "browser": None, "context": None, "page": None, "logged_in": False,
           "login_at": 0.0, "captured": {}}
LOCK = threading.Lock()


def _creds():
    mob = os.environ.get("GIS_MOBILE", "").strip()
    pwd = os.environ.get("GIS_PASSWORD", "")
    if not (re.fullmatch(r"\d{10}", mob) and pwd):
        raise FetchError("Add your GI Viewer login to fetcher/.env: GIS_MOBILE=<10-digit mobile> and "
                         "GIS_PASSWORD=<password>, then restart the fetcher.", 400)
    return mob, pwd


def _debug(tag):
    pages = [S["page"]] if S.get("page") else []
    return eservices_shared.save_debug(pages, f"tngis_{tag}")


def _capture(resp):
    """Keep the biggest PDF / image the viewer downloads (FMB sketch, Patta view)."""
    try:
        ct = (resp.headers.get("content-type") or "").lower()
        if resp.status == 200 and (ct.startswith("application/pdf") or ct.startswith("image/")) and "captcha" not in resp.url.lower():
            body = resp.body()
            if len(body) > 5000:
                S["captured"][resp.url] = (ct, body, time.time())
    except Exception:
        pass


def _ensure_browser():
    if S["page"] is not None:
        try:
            S["page"].title()
            return S["page"]
        except Exception:
            _close()
    S["pw"] = sync_playwright().start()
    S["browser"] = eservices_shared.launch_browser(S["pw"], PLAYWRIGHT_HEADLESS)
    # Location permission answered up front (no "Know your location?" popup). The location given is the
    # plot being checked (set in lookup), so the viewer's own "my location" button goes to that plot.
    S["context"] = S["browser"].new_context(viewport={"width": 1440, "height": 900}, permissions=["geolocation"],
                                            geolocation={"latitude": 11.1, "longitude": 78.6}, ignore_https_errors=False)
    S["context"].on("response", _capture)
    S["context"].add_init_script(_MAP_HOOK)
    S["page"] = S["context"].new_page()
    S["page"].on("dialog", lambda d: (S.setdefault("dialogs", []).append(d.message), d.dismiss()))
    return S["page"]


def _close():
    for k in ("page", "context", "browser"):
        try:
            if S.get(k):
                S[k].close()
        except Exception:
            pass
        S[k] = None
    try:
        if S.get("pw"):
            S["pw"].stop()
    except Exception:
        pass
    S.update(pw=None, logged_in=False, map_mode=None, reloaded_once=False)


def _click_text(page, text, timeout=8000, exact=False):
    """Click the first visible element whose text matches (button, link, tab, icon label)."""
    pat = re.compile(rf"^\s*{re.escape(text)}\s*$", re.I) if exact else re.compile(re.escape(text), re.I)
    for loc in (page.get_by_role("button", name=pat), page.get_by_role("tab", name=pat),
                page.get_by_role("link", name=pat), page.get_by_text(pat)):
        try:
            n = loc.count()
        except Exception:
            n = 0
        for i in range(min(n, 6)):
            el = loc.nth(i)
            try:
                if el.is_visible():
                    el.click(timeout=timeout)
                    return True
            except Exception:
                continue
    return False


def _wait_text(page, text, timeout=15000):
    try:
        page.get_by_text(re.compile(re.escape(text), re.I)).first.wait_for(state="visible", timeout=timeout)
        return True
    except PWTimeout:
        return False


# ------------------------------------------------------------------ login

def _status():
    return {"logged_in": bool(S["logged_in"]), "since": S["login_at"] or None,
            "configured": bool(os.environ.get("GIS_MOBILE") and os.environ.get("GIS_PASSWORD"))}


def status():
    return _status()


def start_login():
    _creds()
    page = _ensure_browser()
    if S["logged_in"]:
        return {"status": "logged_in", **_status()}
    page.goto(VIEWER_URL, timeout=60000, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    # the home page opens a chooser (Existing User / New User); if not, the header has a login button
    if not _wait_text(page, "Existing User", 6000):
        for t in ("Login", "Sign in", "Launch Viewer"):
            if _click_text(page, t, exact=False):
                break
        _wait_text(page, "Existing User", 8000)
    _click_text(page, "Existing User")
    page.wait_for_timeout(800)
    _click_text(page, "Public", exact=True)
    mob, pwd = _creds()
    try:
        page.get_by_placeholder(re.compile(r"Mobile", re.I)).first.fill(mob, timeout=10000)
        page.get_by_placeholder(re.compile(r"Password", re.I)).first.fill(pwd, timeout=5000)
    except PWTimeout:
        raise FetchError(f"The GI Viewer login form did not appear (site changed or slow). Debug: {_debug('no_login_form')}", 502)
    return {"status": "captcha", "captcha_image_base64": _captcha_image(page)}


def _captcha_image(page):
    box = page.get_by_placeholder(re.compile(r"captcha", re.I)).first
    try:
        box.wait_for(state="visible", timeout=8000)
    except PWTimeout:
        raise FetchError(f"No captcha box on the GI Viewer login (site changed?). Debug: {_debug('no_captcha')}", 502)
    # the captcha picture sits just before the input: an <img>/<canvas> near it in the login form
    shot = page.evaluate("""() => {
      const input = [...document.querySelectorAll('input')].find(i => /captcha/i.test(i.placeholder || ''));
      let el = input; for (let up = 0; up < 5 && el; up++) {
        el = el.parentElement; if (!el) break;
        const c = el.querySelector('img[src*="captcha" i], canvas, img:not([src*="logo" i]):not([src*="emblem" i])');
        if (c && c !== input) { c.setAttribute('data-pc-captcha', '1'); return true; }
      } return false; }""")
    loc = page.locator("[data-pc-captcha='1']").first if shot else box.locator("xpath=..")
    try:
        return "data:image/png;base64," + base64.b64encode(loc.screenshot(timeout=8000)).decode()
    except Exception:
        raise FetchError(f"Could not read the GI Viewer captcha image. Debug: {_debug('captcha_shot')}", 502)


def new_captcha():
    page = _ensure_browser()
    for t in ("refresh", "reload"):
        try:
            page.locator(f"[title*='{t}' i], [aria-label*='{t}' i], .fa-refresh, .fa-rotate-right, .bi-arrow-clockwise").first.click(timeout=2000)
            break
        except Exception:
            pass
    page.wait_for_timeout(800)
    return {"status": "captcha", "captcha_image_base64": _captcha_image(page)}


_SUBMIT_JS = r"""() => {
  // the "Login →" button INSIDE the login form (next to the captcha), not the header's "Login" button
  const input = [...document.querySelectorAll('input')].find(i => /captcha/i.test(i.placeholder || '') && i.offsetParent !== null);
  let el = input;
  for (let up = 0; up < 8 && el; up++) {
    el = el.parentElement; if (!el) break;
    const b = [...el.querySelectorAll('button, input[type=submit], a')].find(x => /log\s*in/i.test(x.innerText || x.value || '') && x.offsetParent !== null);
    if (b) { b.setAttribute('data-pc-submit', '1'); return true; }
  }
  return false;
}"""

_LOGGED_IN_JS = r"""() => {
  const vis = e => e && e.offsetParent !== null;
  const cap = [...document.querySelectorAll('input')].some(i => /captcha/i.test(i.placeholder || '') && vis(i));
  const pass = [...document.querySelectorAll('input[type=password]')].some(vis);
  const text = document.body.innerText || '';
  const out = /log\s*out|sign\s*out|my\s*profile|welcome/i.test(text);
  return {cap, pass, out};
}"""


def submit_login(captcha_text):
    page = _ensure_browser()
    if not captcha_text.strip():
        raise FetchError("Type the captcha.", 400)
    box = page.get_by_placeholder(re.compile(r"captcha", re.I)).first
    box.fill(captcha_text.strip())
    S["dialogs"] = []
    if page.evaluate(_SUBMIT_JS):
        page.locator("[data-pc-submit='1']").first.click()
    else:
        box.press("Enter")                              # no button found next to the captcha: submit the form
    # Logged in only when the login form (password + captcha) has stayed gone for ~2 s,
    # or the page shows a logout / profile link. A quick redraw of the form is not a login.
    gone = 0
    for _ in range(40):                                 # up to ~20 s
        page.wait_for_timeout(500)
        msg = _visible_message(page)
        if msg and re.search(r"invalid|incorrect|wrong|failed|not\s+match|error|expired", msg, re.I):
            print(f"[tngis] login refused: {msg!r}", flush=True)
            return {"status": "login_failed", "message": f"GI Viewer says: {msg}", "captcha_image_base64": _safe_captcha(page)}
        st = page.evaluate(_LOGGED_IN_JS)
        gone = gone + 1 if not (st["cap"] or st["pass"]) else 0
        if st["out"] and not st["cap"] or gone >= 4:
            S.update(logged_in=True, login_at=time.time())
            print("[tngis] logged in (login form closed)", flush=True)
            _open_viewer(page)
            return {"status": "logged_in", **_status()}
    print("[tngis] login form still showing after 20 s", flush=True)
    return {"status": "login_failed", "message": "The GI Viewer login did not go through (wrong captcha, or wrong mobile / password in fetcher/.env). Type the new captcha.",
            "captcha_image_base64": _safe_captcha(page)}


def _safe_captcha(page):
    try:
        return _captcha_image(page)
    except FetchError:
        return ""


def _visible_message(page):
    if S.get("dialogs"):
        return S["dialogs"][-1]
    try:
        return page.evaluate("""() => { const sel = '.toast, .swal2-popup, .alert, .error, .invalid-feedback, [role=alert], .text-danger';
          const t = [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null).map(e => e.innerText.trim()).filter(Boolean);
          return t.length ? t[t.length - 1].slice(0, 200) : ''; }""")
    except Exception:
        return ""


def _open_viewer(page):
    """After login, get to the map page (map-viewer/index.html). Never reloads a working map page:
    a reload can make the GI Viewer forget the login."""
    on_map_page = "map-viewer" in (page.url or "")
    if on_map_page and S.get("map_mode") == "locate":
        return                                          # known: map object hidden, the ⌖ button works – stay on this page
    if _map_ready(page):
        return
    if "map-viewer" not in (page.url or ""):
        if not _click_text(page, "Launch Viewer") and MAP_URL.startswith("http"):
            page.goto(MAP_URL, timeout=60000, wait_until="domcontentloaded")
    for _ in range(40):                                 # up to ~20 s for the map to draw
        page.wait_for_timeout(500)
        if _map_ready(page):
            print(f"[tngis] map found ({page.evaluate('() => window.__pcMap && window.__pcMap.kind')})", flush=True)
            return
    # No reload here: reloading can log the GI Viewer out. The ⌖ "my location" button is used instead.
    print(f"[tngis] map object not found on {page.url} – will use the viewer's 'my location' button", flush=True)


_FIND_MAP_JS = """() => {
  const shown0 = el => { if (!el || el.offsetParent === null) return false; const r = el.getBoundingClientRect(); return r.width > 200 && r.height > 200; };
  if (window.__pcHookLate && !window.__pcOlMap && !window.__pcLeafletMap) window.__pcHookLate();
  if (window.__pcOlMap && shown0(window.__pcOlMap.getTargetElement())) { window.__pcMap = {kind: 'ol', map: window.__pcOlMap}; return 'ol'; }
  if (window.__pcLeafletMap && shown0(window.__pcLeafletMap.getContainer())) { window.__pcMap = {kind: 'leaflet', map: window.__pcLeafletMap}; return 'leaflet'; }
  // or a map object in a global variable (OpenLayers: getView; Leaflet: setView)
  for (const k of Object.keys(window)) {
    let v; try { v = window[k]; } catch (e) { continue; }
    if (!v || typeof v !== 'object') continue;
    try {
      const shown = el => { if (!el || el.offsetParent === null) return false; const r = el.getBoundingClientRect(); return r.width > 200 && r.height > 200; };
      if (typeof v.getView === 'function' && typeof v.getTargetElement === 'function' && shown(v.getTargetElement())) { window.__pcMap = {kind: 'ol', map: v}; return 'ol'; }
      if (typeof v.setView === 'function' && typeof v.getCenter === 'function' && typeof v.latLngToContainerPoint === 'function' && shown(v.getContainer())) { window.__pcMap = {kind: 'leaflet', map: v}; return 'leaflet'; }
    } catch (e) {}
  }
  return '';
}"""


def _map_ready(page):
    try:
        return bool(page.evaluate(_FIND_MAP_JS))
    except Exception:
        return False


_CENTRE_JS = """([lat, lon]) => {
  const m = window.__pcMap; if (!m) return null;
  if (m.kind === 'leaflet') {
    m.map.setView([lat, lon], 19, {animate: false});
    const p = m.map.latLngToContainerPoint([lat, lon]); const r = m.map.getContainer().getBoundingClientRect();
    return {x: r.left + p.x, y: r.top + p.y};
  }
  const view = m.map.getView(); const proj = view.getProjection().getCode();
  let c = [lon, lat];
  if (proj !== 'EPSG:4326' && window.ol && ol.proj) c = ol.proj.fromLonLat([lon, lat], proj);
  else if (proj === 'EPSG:3857') { const x = lon * 20037508.34 / 180; let y = Math.log(Math.tan((90 + lat) * Math.PI / 360)) / (Math.PI / 180); c = [x, y * 20037508.34 / 180]; }
  view.setCenter(c); view.setZoom(19); m.map.renderSync && m.map.renderSync();
  const px = m.map.getPixelFromCoordinate(c); const r = m.map.getTargetElement().getBoundingClientRect();
  return px ? {x: r.left + px[0], y: r.top + px[1]} : null;
}"""


# ------------------------------------------------------------------ one plot

def lookup(payload):
    if not S["logged_in"]:
        return {"status": "need_login", **_status()}
    page = _ensure_browser()
    S["captured"].clear()
    lat, lon = payload.get("lat"), payload.get("lon")
    print(f"[tngis] lookup survey {payload.get('survey_no')!r} at {lat},{lon}", flush=True)
    if lat is not None and lon is not None:
        try:
            S["context"].set_geolocation({"latitude": float(lat), "longitude": float(lon), "accuracy": 5})
            perm = page.evaluate("() => navigator.permissions ? navigator.permissions.query({name: 'geolocation'}).then(p => p.state) : 'n/a'")
            print(f"[tngis] location permission: {perm}", flush=True)
        except Exception as e:
            print(f"[tngis] could not set the location: {e}", flush=True)
    _open_viewer(page)
    if _session_lost(page):
        S["logged_in"] = False
        return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again (one captcha).", **_status()}

    _close_popups(page)                                 # previous plot's box / panels

    # 1) Land Parcel Information
    info_text = ""
    if lat is not None and lon is not None and S.get("map_mode") != "locate" and _map_ready(page):
        pt = page.evaluate(_CENTRE_JS, [float(lat), float(lon)])
        page.wait_for_timeout(2500)                      # let the tiles / parcels draw
        if pt:
            page.mouse.click(pt["x"], pt["y"])
            if _wait_text(page, "Land Parcel Information", 15000):
                info_text = _panel_text(page, "Land Parcel Information", ["Survey", "District"])
    if not info_text and lat is not None:
        info_text = _via_my_location(page)              # fallback: the viewer's own "my location" button
        if info_text:
            S["map_mode"] = "locate"
    if not info_text:
        if _login_form_open(page):
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer is asking to log in again.", **_status()}
        why = "the GI Viewer map was not found on the page" if not _map_ready(page) else "no 'Land Parcel Information' box appeared after clicking the plot"
        raise FetchError(f"Could not open this plot in the GI Viewer ({why}). Debug screenshot: {_debug('no_parcel_popup')}", 502)
    info = _parse_info(info_text)
    want = str(payload.get("survey_no") or "").strip().upper()
    if want and info.get("survey") and info["survey"].upper().split("/")[0] != want.split("/")[0]:
        print(f"[tngis] clicked parcel is survey {info.get('survey')!r}, expected {want!r}", flush=True)
        info["survey_mismatch"] = True

    out = {"status": "success", "info": info, "source": "TNGIS Tamil Nilam – GI Viewer", "when": time.time()}

    # 2) Patta: Ownership Details / Land Details / Patta View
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

    # 3) FMB
    S["captured"].clear()
    if _click_text(page, "FMB", exact=True):
        page.wait_for_timeout(4000)
        out["fmb"] = _save_view(page, "fmb")
    # 4) Guideline value: record what NEW text appears after the click (no guessing of headings),
    #    and keep a PDF / image if the viewer opens one.
    S["captured"].clear()
    before = set(_visible_lines(page))
    if _click_text(page, "G-Value", exact=True) or _click_text(page, "Guideline", exact=False):
        new = []
        for _ in range(20):                               # up to ~10 s
            page.wait_for_timeout(500)
            new = [l for l in _visible_lines(page) if l not in before]
            if any(re.search(r"\d", l) for l in new) and len(new) >= 2:
                page.wait_for_timeout(1000)               # let the rest of the table fill
                new = [l for l in _visible_lines(page) if l not in before]
                break
        out["guideline_text"] = "\n".join(new)[:1500]
        if S["captured"]:
            out["guideline_file"] = _save_view(page, "gvalue")
        print(f"[tngis] G-Value: {len(new)} new line(s) on screen{' + a file' if out.get('guideline_file') else ''}; "
              f"first: {new[:4]!r}", flush=True)
        if not new and not out.get("guideline_file"):
            out["guideline_error"] = f"G-Value showed nothing PlotChoice could read. Debug: {_debug('gvalue')}"
    else:
        print("[tngis] G-Value icon not found", flush=True)
        out["guideline_error"] = "G-Value icon not found."

    # 5) N-Facility: nearest government facilities in every category
    try:
        out["facilities"] = _read_facilities(page)
    except Exception as e:  # noqa: BLE001
        out["facilities_error"] = f"N-Facility could not be read: {e}"
        print(f"[tngis] N-Facility failed: {e}", flush=True)

    joined = " ".join([out.get("land_details_text", ""), " ".join(" ".join(r) for r in out.get("land_details_rows", []))])
    out["land"] = a_register_service.classify(joined)     # temple / poramboke / water body words, if Land Details shows them
    print(f"[tngis] ULPIN {info.get('ulpin')!r} survey {info.get('survey')}/{info.get('subdiv')} · "
          f"owners {len(out.get('owners', []))} · fmb {'yes' if out.get('fmb') else 'no'}", flush=True)
    return out


def _login_form_open(page):
    """True when the GI Viewer is showing its login form (password / captcha box visible)."""
    try:
        st = page.evaluate(_LOGGED_IN_JS)
        return bool(st["cap"] or st["pass"])
    except Exception:
        return False


_MAP_BOX_JS = r"""() => {
  // the map area: the biggest visible canvas / map viewport
  let best = null;
  for (const el of document.querySelectorAll('.ol-viewport, .leaflet-container, canvas, .map, #map')) {
    if (el.offsetParent === null && getComputedStyle(el).position !== 'fixed') continue;
    const r = el.getBoundingClientRect(); const a = r.width * r.height;
    if (r.width > 300 && r.height > 300 && (!best || a > best.a)) best = {a, x: r.left + r.width / 2, y: r.top + r.height / 2};
  } return best; }"""


def _via_my_location(page):
    """Press the viewer's 'my location' button (location = the plot), wait for it to zoom, click the map centre."""
    hit = False
    for sel in ("[title*='location' i]", "[aria-label*='location' i]", "[title*='locate' i]", "[aria-label*='locate' i]",
                "[title*='current' i]", "[title*='gps' i]", "[data-original-title*='location' i]",
                ".ol-geolocate, .geolocate, .locate, #locate, .fa-crosshairs, .bi-crosshair, .fa-location-crosshairs",
                "[class*='locat' i], [class*='gps' i], [class*='crosshair' i], [id*='locat' i], [id*='gps' i]",
                "i:text-is('my_location'), i:text-is('gps_fixed'), span:text-is('my_location'), span:text-is('gps_fixed')"):
        try:
            loc = page.locator(sel)
            for i in range(min(loc.count(), 4)):
                if loc.nth(i).is_visible():
                    loc.nth(i).click(timeout=3000)
                    hit = True
                    break
        except Exception:
            continue
        if hit:
            break
    if not hit:
        print("[tngis] 'my location' button not found", flush=True)
        return ""
    print("[tngis] used the viewer's 'my location' button", flush=True)
    page.wait_for_timeout(5000)                         # zoom animation + parcels drawing
    box = page.evaluate(_MAP_BOX_JS)
    if not box:
        return ""
    page.mouse.click(box["x"], box["y"])
    if _wait_text(page, "Land Parcel Information", 15000):
        return _panel_text(page, "Land Parcel Information", ["Survey", "District"])
    return ""


# categories seen in the GI Viewer's N-Facility carousel (used if the carousel can't be read itself)
KNOWN_FACILITIES = ["District Collectrate", "Village Panchayat Office", "eSevai Centre", "District Revenue Officer",
                    "Police Stations", "Ration Shop", "Fire Stations", "Health Sub Centre", "Primary Health Centre",
                    "District Hospital", "Medical College Hospital", "Taluk Office", "Petrol Bunks", "TASMAC Shops",
                    "Schools", "Hospitals"]

_FAC_LABELS_JS = r"""() => {
  // the N-Facility box: the smallest visible block that holds the heading and the category pictures
  const heads = [...document.querySelectorAll('*')].filter(e => e.offsetParent !== null && /Nearby Facilities Information/i.test(e.innerText || '') && (e.innerText || '').length < 20000);
  let box = null;
  for (const h of heads) { if (h.querySelectorAll('img').length >= 4 && (!box || h.innerText.length < box.innerText.length)) box = h; }
  if (!box) return [];
  document.querySelectorAll('[data-pc-fac]').forEach(e => e.removeAttribute('data-pc-fac'));
  // a category = the smallest element holding one picture and a short label
  const out = [];
  for (const img of box.querySelectorAll('img')) {
    let el = img.parentElement;
    for (let up = 0; up < 4 && el && el !== box; up++) {
      const t = (el.innerText || '').trim();
      if (t.length >= 3 && t.length <= 60 && el.querySelectorAll('img').length === 1) {
        if (!out.some(o => o.label === t)) { el.setAttribute('data-pc-fac', String(out.length)); out.push({label: t.replace(/\s+/g, ' ')}); }
        break;
      }
      el = el.parentElement;
    }
  }
  return out.map(o => o.label);
}"""

_FAC_TEXT_JS = r"""() => {
  const heads = [...document.querySelectorAll('*')].filter(e => e.offsetParent !== null && /Nearby Facilities Information/i.test(e.innerText || '') && (e.innerText || '').length < 20000);
  let box = null; for (const h of heads) { if (!box || h.innerText.length < box.innerText.length) { if (/\d+(\.\d+)?\s*Km/i.test(h.innerText) || !box) box = h; } }
  return box ? box.innerText : '';
}"""

_FAC_ROW = re.compile(r"(?m)^\s*(\d{1,2})\.?\s+(.+?)\s+(\d+(?:\.\d+)?)\s*Km\b", re.I)


def _facility_rows(text):
    t = (text or "").replace("\t", " ")
    rows = []
    for m in _FAC_ROW.finditer(t):
        rows.append({"name": re.sub(r"\s+", " ", m.group(2)).strip(), "km": float(m.group(3))})
    return rows


def _read_facilities(page, keep=25):      # keep every row the viewer lists (it shows a handful per category)
    """Open N-Facility, click every category, read the nearest few (name, km) of each."""
    if not (_click_text(page, "N-Facility", exact=True) or _click_text(page, "N-Facility")):
        raise RuntimeError("N-Facility icon not found")
    if not _wait_text(page, "Nearby Facilities Information", 15000):
        raise RuntimeError("the Nearby Facilities box did not open")
    page.wait_for_timeout(1200)
    labels = page.evaluate(_FAC_LABELS_JS)
    use_marks = bool(labels)
    if not labels:
        labels = KNOWN_FACILITIES
    print(f"[tngis] N-Facility: {len(labels)} categories", flush=True)
    result, last_rows = {}, None
    for i, label in enumerate(labels):
        try:
            if use_marks:     # click the picture itself (works even when the carousel has scrolled it out of view)
                page.locator(f"[data-pc-fac='{i}']").first.evaluate("e => (e.querySelector('img') || e).click()")
            elif not _click_text(page, label, exact=True):
                continue
        except Exception:
            continue
        rows = []
        want = re.sub(r"\s+", " ", label).lower()
        for _ in range(16):                                  # up to ~8 s for the list to change
            page.wait_for_timeout(500)
            txt = page.evaluate(_FAC_TEXT_JS)
            heading_ok = f"({want})" in re.sub(r"\s+", " ", txt).lower()
            rows = _facility_rows(txt)
            if rows and (heading_ok or rows != last_rows):
                break
            if heading_ok and "no record" in txt.lower():
                rows = []
                break
        if rows and rows != last_rows:
            result[label] = rows[:keep]
            last_rows = rows
        else:
            result[label] = []
    found = sum(1 for v in result.values() if v)
    print(f"[tngis] N-Facility: read {found} of {len(labels)} categories", flush=True)
    return result


def _session_lost(page):
    lost = _login_form_open(page)
    if lost:
        print(f"[tngis] GI Viewer is showing its login again (page: {page.url}). "
              f"Logged in {int((time.time() - S['login_at']) / 60) if S['login_at'] else '?'} min ago.", flush=True)
    return lost


def _close_popups(page):
    """Close the previous parcel box / panels (their × buttons) so the next click starts clean."""
    try:
        page.keyboard.press("Escape")
        page.evaluate("""() => {
          for (const el of document.querySelectorAll('button, span, i, a, div')) {
            if (el.offsetParent === null) continue;
            const t = (el.innerText || el.getAttribute('aria-label') || el.title || '').trim();
            if (/^(×|✕|x|close)$/i.test(t) || el.classList.contains('btn-close') || el.classList.contains('close')) {
              const box = el.closest('div'); if (box && /Land Parcel Information|Ownership Details|Guideline|FMB/i.test(box.parentElement?.innerText || '')) el.click();
            }
          } }""")
        page.wait_for_timeout(500)
    except Exception:
        pass


def _panel_text(page, heading, must=None):
    """innerText of the smallest visible box that contains the heading (and the 'must' words)."""
    try:
        return page.evaluate("""([h, must]) => {
          const re = new RegExp(h, 'i'); const need = (must || []).map(m => new RegExp(m, 'i')); let best = null;
          for (const el of document.querySelectorAll('div, section, aside, article, .modal, .popup, .card')) {
            if (el.offsetParent === null) continue; const t = el.innerText || '';
            if (!re.test(t) || t.length > 20000 || !need.every(n => n.test(t))) continue;
            if (t.length <= h.length + 20) continue;
            if (!best || t.length < best.innerText.length) best = el;
          } return best ? best.innerText : ''; }""", [heading, must or []])
    except Exception:
        return ""


def _parse_info(text):
    """Read the 'Land Parcel Information' box. Labels and values can come on one line or the next,
    depending on how the page lays out its grid, so each value is found by its own shape."""
    t = re.sub(r"[ \t]+", " ", text or "")
    info = {}
    for k in ("district", "taluk", "village"):
        m = re.search(rf"{k}\s*:\s*\n?\s*([^\n]+)", t, re.I)
        if m:
            v = m.group(1).strip()
            info[k] = v.split(" / ")[0].strip()
            if " / " in v:
                info[k + "_ta"] = v.split(" / ", 1)[1].strip()
    m = re.search(r"LGD\s*Code\s*:\s*(\d+)\s*(?:\((\w+)\))?", t, re.I)
    if m:
        info["lgd"] = m.group(1)
        if m.group(2):
            info["area_type"] = m.group(2)
    m = re.search(r"\b(\d{3}[A-Z0-9]{11})\b", t)                 # ULPIN: 14 characters, starts with digits
    if not m:                                                    # else: the first ID-like word after the "ULPIN" label
        m = re.search(r"ULPIN\s*:?(?:\s*Centroid\s*:?)?(?:\s*Survey)?(?:\s*Sub)?\s*([0-9A-Z]{8,20})\b", t, re.I)
    if m and m.group(1).upper() not in ("CENTROID", "SURVEY", "NUMBER"):
        info["ulpin"] = m.group(1).upper()
    elif re.search(r"ULPIN", t, re.I):
        print(f"[tngis] ULPIN label seen but no value read; text near it: {t[t.upper().find('ULPIN'):][:120]!r}", flush=True)
    m = re.search(r"Survey\b.*?Number\s*:\s*([0-9A-Z/]+)", t, re.I | re.S)
    if m:
        info["survey"] = m.group(1)
    m = re.search(r"Sub\b.*?Division\s*:\s*([0-9A-Z\-]+)", t, re.I | re.S)
    if m:
        info["subdiv"] = m.group(1)
    m = re.search(r"\b(\d{1,2}\.\d{4,})\s*,\s*(\d{2}\.\d{4,})", t)
    if m:
        info["centroid"] = [float(m.group(1)), float(m.group(2))]
    return info


def _visible_lines(page):
    try:
        return page.evaluate("""() => (document.body.innerText || '').split('\\n').map(s => s.trim()).filter(s => s.length > 1 && s.length < 300)""")
    except Exception:
        return []


def _visible_table(page):
    try:
        return page.evaluate("""() => {
          const tables = [...document.querySelectorAll('table')].filter(t => t.offsetParent !== null);
          const t = tables[tables.length - 1]; if (!t) return [];
          return [...t.rows].map(r => [...r.cells].map(c => c.innerText.trim())).filter(r => r.some(Boolean)); }""")
    except Exception:
        return []


def _table_after(page, heading):
    rows = _visible_table(page)
    return rows[:50]


def _save_view(page, kind):
    """The newest captured PDF/image, else a screenshot of the panel that just opened."""
    stamp = f"{kind}_{int(time.time() * 1000)}"
    if S["captured"]:
        url, (ct, body, _) = max(S["captured"].items(), key=lambda kv: kv[1][2])
        ext = ".pdf" if "pdf" in ct else ".png" if "png" in ct else ".jpg"
        path = os.path.join(DOWNLOAD_DIR, stamp + ext)
        with open(path, "wb") as f:
            f.write(body)
        S["captured"].clear()
        return {"file": os.path.basename(path), "type": ct, "from": "download"}
    path = os.path.join(DOWNLOAD_DIR, stamp + ".png")
    try:
        heading = {"patta": "Patta View", "fmb": "FMB"}.get(kind, kind)
        done = page.evaluate("""(h) => { const re = new RegExp(h, 'i'); let best = null;
          for (const el of document.querySelectorAll('div, section, .modal, .card')) {
            if (el.offsetParent === null) continue; const t = el.innerText || '';
            if (re.test(t) && el.querySelector('img, canvas, iframe, embed, object, svg, table')) {
              const r = el.getBoundingClientRect(); if (r.width > 200 && r.height > 150 && (!best || r.width * r.height < best.a)) best = {el, a: r.width * r.height}; } }
          if (best) { best.el.setAttribute('data-pc-shot', '1'); return true; } return false; }""", heading)
        if done:
            page.locator("[data-pc-shot='1']").first.screenshot(path=path)
            page.evaluate("() => document.querySelectorAll('[data-pc-shot]').forEach(e => e.removeAttribute('data-pc-shot'))")
        else:
            page.screenshot(path=path)
        return {"file": os.path.basename(path), "type": "image/png", "from": "screenshot"}
    except Exception:
        return None


def file_path(name):
    if not re.fullmatch(r"[\w.\-]{1,80}", name or ""):
        return ""
    return os.path.join(DOWNLOAD_DIR, name)


def logout():
    _close()
    S.update(logged_in=False, login_at=0.0)
    return {"status": "logged_out"}