from ..browser.click_text import _click_text
from ..config import MAP_URL
from ..state import S
from .map_ready import _map_ready


def _open_viewer(page):
    """Get to the map page after login without reloading it, because a reload can drop the GI Viewer login."""
    on_map_page = "map-viewer" in (page.url or "")
    if on_map_page and S.get("map_mode") == "locate":
        return                                          # the map object is hidden here; "my location" works
    if _map_ready(page):
        return
    if "map-viewer" not in (page.url or ""):
        if not _click_text(page, "Launch Viewer") and MAP_URL.startswith("http"):
            page.goto(MAP_URL, timeout=60000, wait_until="domcontentloaded")
    for _ in range(40):
        page.wait_for_timeout(500)
        if _map_ready(page):
            print(f"[tngis] map found ({page.evaluate('() => window.__pcMap && window.__pcMap.kind')})", flush=True)
            return
    print(f"[tngis] map object not found on {page.url} – will use the viewer's 'my location' button", flush=True)
