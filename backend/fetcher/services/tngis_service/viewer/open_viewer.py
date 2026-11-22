from ..browser.click_text import _click_text
from ..config import MAP_URL
from ..state import S
from .map_ready import _map_ready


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
