import socket
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import _targets
import pytest
from playwright.sync_api import sync_playwright

pytestmark = pytest.mark.web

FACTS = {
    "ec": {"survey": "369", "sro": "Iluppur", "reg_district": "Pudukottai", "reg_village": "Vilathuppatty",
           "from": "1996-01-01", "to": "2026-11-04", "nil": False},
    "loans": {"verdict": "1 loan(s) with no release in this EC.", "open_loans": 1, "method": "rules",
              "unmatched_closers": [],
              "loans": [{"doc_no": "4567/2019", "date": "02-02-2019", "nature": "mortgage", "amount": "100000",
                         "status": "open", "closed_by": []}],
              "entries": [{"doc_no": "4567/2019", "date": "02-02-2019", "nature": "mortgage", "kind": "loan",
                           "status": "open", "closed_by": []}]},
}


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def site():
    try:
        urllib.request.urlopen("https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js", timeout=8).close()
    except Exception:
        pytest.skip("MapLibre CDN not reachable")
    mock = _targets.load_mock_fetcher()
    fport = _free_port()
    fsrv = ThreadingHTTPServer(("127.0.0.1", fport), mock.H)
    threading.Thread(target=fsrv.serve_forever, daemon=True).start()
    bridge = _targets.load("bridge")
    previous = bridge.FETCHER_URL
    bridge.FETCHER_URL = f"http://127.0.0.1:{fport}"
    app = _targets.load("map_app")
    port = _free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), app.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()
    fsrv.shutdown()
    bridge.FETCHER_URL = previous


@pytest.fixture(scope="module")
def page(site):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 900})
        for pattern in ("**/tile.openstreetmap.org/**", "**/*arcgisonline.com/**", "**/*opentopomap.org/**",
                        "**/fonts.openmaptiles.org/**"):
            ctx.route(pattern, lambda r: r.abort())
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.errors = errors
        pg.goto(site + "/")
        pg.wait_for_function("typeof map !== 'undefined' && map.isStyleLoaded()", timeout=30000)
        yield pg
        browser.close()


def test_globals_exist(page):
    names = page.evaluate("""() => ({DS: typeof DS, Docs: typeof Docs, LandReport: typeof LandReport,
        show: typeof show, map: typeof map, current: typeof current})""")
    assert names == {"DS": "object", "Docs": "object", "LandReport": "object",
                     "show": "function", "map": "object", "current": "object"}


def test_select_plot_and_open_ec_dialog(page):
    page.evaluate("goTo('639259', '369')")
    page.wait_for_selector("#info", state="visible", timeout=15000)
    assert page.inner_text("#iSurvey") == "369"
    assert page.inner_text("#iVill") == "Vilathuppatti"
    assert page.evaluate("current.survey_no") == "369"

    page.click("#actEC")
    page.wait_for_selector("#docModal", state="visible")
    page.wait_for_function("document.querySelectorAll('#eZ option').length > 0", timeout=15000)
    assert page.input_value("#eSv") == "369"
    page.click("#docClose")
    page.wait_for_selector("#docModal", state="hidden")


def test_report_without_ec_starts_run_fully_flow(page):
    page.evaluate("Object.keys(Docs.facts()).forEach(k => delete Docs.facts()[k])")
    page.click("#actReport")
    page.wait_for_selector("#docModal", state="visible")
    page.wait_for_selector("#eSkip", state="visible")
    page.click("#docClose")
    page.wait_for_selector("#docModal", state="hidden")


def test_land_report_renders_with_injected_facts_and_prints(page):
    page.evaluate("facts => Object.assign(Docs.facts(), facts)", FACTS)
    page.click("#actReport")
    page.wait_for_selector("#rModal", state="visible", timeout=15000)
    frame = page.frame_locator("#rmFrame")
    frame.locator("#landReport").wait_for(state="attached", timeout=15000)
    frame.locator("#rHead").wait_for(state="visible")
    assert "Vilathuppatti" in frame.locator("h1").inner_text()
    assert frame.locator("#rSum").inner_text().strip()
    body = frame.locator("#landReport").inner_text()
    assert "Encumbrance certificate analysis" in body and "4567/2019" in body
    assert "1 open loan" in body or "Open loan" in body
    page.wait_for_function("document.getElementById('rmAi').className.includes('off') "
                           "|| document.getElementById('rmAi').className.includes('done')", timeout=20000)

    page.evaluate("""() => { window.__printed = 0;
        document.getElementById('rmFrame').contentWindow.print = () => { window.__printed++; }; }""")
    page.click("#rmPdf")
    assert page.evaluate("window.__printed") == 1

    snapshot = page.evaluate("""() => {
        const d = document.getElementById('rmFrame').contentDocument;
        return '<!doctype html>\\n' + d.documentElement.outerHTML.replace('class="reportOpen inModal"', 'class="reportOpen"');
    }""")
    printer = page.context.new_page()
    printer.set_content(snapshot, wait_until="load")
    pdf = printer.pdf(format="A4", print_background=True)
    printer.close()
    assert pdf.startswith(b"%PDF") and len(pdf) > 10_000

    page.click("#rmClose")
    page.wait_for_selector("#rModal", state="hidden")
    assert page.errors == []


@pytest.fixture()
def tasmac_page(site, page):
    """A page of its own in the same browser, so the TASMAC checks do not depend on what the tests above left open."""
    pg = page.context.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.goto(site + "/")
    pg.wait_for_function("typeof map !== 'undefined' && map.isStyleLoaded()", timeout=30000)
    yield pg
    pg.close()


def test_tasmac_distance_row_map_line_layer_toggle_and_report_card(tasmac_page):
    if not (_targets.REPO / "data" / "tasmac_shops.json").exists():
        pytest.skip("data/tasmac_shops.json is not built (python tools/build_tasmac.py)")
    page = tasmac_page
    page.evaluate("goTo('639259', '369')")
    page.wait_for_selector("#iTasmac", state="visible", timeout=15000)
    row = page.inner_text("#iTasmac")
    assert "TASMAC shop" in row and "Operating shops within 500 m" in row and "tasmac.tn.gov.in" in row
    assert "on" in page.get_attribute("#actTasmac", "class").split()
    assert page.evaluate("current.tasmac.nearest.status") == "trading"

    # the dashed line to the nearest shop is drawn, and cleared when the panel closes
    page.wait_for_function("map.querySourceFeatures('tasmac-link').length > 0", timeout=15000)

    # "Show ... on the map" zooms out so that the plot and its nearest shop are both in view
    page.wait_for_function("!map.isMoving()", timeout=15000)
    page.click("#tasmacShow")
    page.wait_for_function("map.getZoom() < 15 && !map.isMoving()", timeout=15000)
    page.click("#iClose")
    page.wait_for_function("map.querySourceFeatures('tasmac-link').length === 0", timeout=15000)

    # the shop dots follow the layer checkbox
    page.evaluate("map.jumpTo({center: [78.82, 10.37], zoom: 13})")
    page.wait_for_function("map.querySourceFeatures('tasmac').length > 0", timeout=15000)
    assert page.evaluate("map.getLayoutProperty('tasmac-dot', 'visibility') !== 'none'")
    page.uncheck("[data-layer=tasmac]")
    assert page.evaluate("map.getLayoutProperty('tasmac-dot', 'visibility')") == "none"
    page.check("[data-layer=tasmac]")
    assert page.evaluate("map.getLayoutProperty('tasmac-dot', 'visibility')") == "visible"

    # the land report has its own TASMAC section
    page.evaluate("goTo('639259', '369')")
    page.wait_for_selector("#iTasmac", state="visible", timeout=15000)
    page.evaluate("facts => Object.assign(Docs.facts(), facts)", FACTS)
    page.evaluate("LandReport.open({force: true})")        # what the app calls once its document steps are done
    page.wait_for_selector("#rModal", state="visible", timeout=15000)
    frame = page.frame_locator("#rmFrame")
    frame.locator("#landReport").wait_for(state="attached", timeout=15000)
    body = frame.locator("#landReport").inner_text().lower()      # the report prints its labels in capitals
    assert "tasmac shops" in body and "nearest operating shop" in body and "operating shops within" in body
    assert "confirm on site before relying on a distance" in body
    assert "operating tasmac shop is" in body                    # the sentence in the summary
    page.click("#rmClose")
    page.wait_for_selector("#rModal", state="hidden")
    assert page.errors == []
