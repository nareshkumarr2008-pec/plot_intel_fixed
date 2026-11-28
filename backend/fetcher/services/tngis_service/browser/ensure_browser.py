from playwright.sync_api import sync_playwright

from core.config import PLAYWRIGHT_HEADLESS
from services import eservices_shared

from ..state import S
from .capture import _capture
from .close import _close


# The viewer keeps its map private; this init script notes the map object when it is created so the map can be
# moved to the plot, as a person would pan there.
_MAP_HOOK = r"""(() => {
  const hookOl = ol => { try { for (const C of [ol.PluggableMap, ol.Map]) { if (!C || !C.prototype || C.prototype.__pc) continue;
      const P = C.prototype, orig = P.render; P.__pc = 1; P.render = function () { window.__pcOlMap = this; return orig.apply(this, arguments); }; } } catch (e) {} };
  const hookL = L => { try { L.Map.addInitHook(function () { window.__pcLeafletMap = this; }); } catch (e) {} };
  let _ol, _L;
  try { Object.defineProperty(window, 'ol', {configurable: true, get() { return _ol; }, set(v) { _ol = v; hookOl(v); }}); } catch (e) {}
  try { Object.defineProperty(window, 'L', {configurable: true, get() { return _L; }, set(v) { _L = v; hookL(v); }}); } catch (e) {}
  window.__pcHookLate = () => { if (window.ol) hookOl(window.ol); window.dispatchEvent(new Event('resize')); };
})();"""


def _ensure_browser():
    if S["page"] is not None:
        try:
            S["page"].title()
            return S["page"]
        except Exception:
            _close()
    S["pw"] = sync_playwright().start()
    S["browser"] = eservices_shared.launch_browser(S["pw"], PLAYWRIGHT_HEADLESS)
    # Granting geolocation avoids the permission prompt; lookup sets it to the plot so "my location" goes there.
    S["context"] = S["browser"].new_context(viewport={"width": 1440, "height": 900}, permissions=["geolocation"],
                                            geolocation={"latitude": 11.1, "longitude": 78.6}, ignore_https_errors=False)
    S["context"].on("response", _capture)
    S["context"].add_init_script(_MAP_HOOK)
    S["page"] = S["context"].new_page()
    S["page"].on("dialog", lambda d: (S.setdefault("dialogs", []).append(d.message), d.dismiss()))
    return S["page"]
