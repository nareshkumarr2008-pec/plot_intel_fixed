from playwright.sync_api import sync_playwright

from core.config import PLAYWRIGHT_HEADLESS
from services import eservices_shared

from ..state import S
from .capture import _capture
from .close import _close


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
