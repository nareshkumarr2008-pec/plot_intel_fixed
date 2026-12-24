import json
import urllib.error
import urllib.request

import _targets
from shapely.geometry import Polygon

map_app = _targets.load("map_app")
import parcel_store  # noqa: E402  (on sys.path via map_app / backend)

from test_map_api_baseline import fixture_layers, get  # noqa: E402


def test_clean_village_index_picks_max_plot_count_and_drops_corrupt():
    rows = [
        {"code": "638059", "name": "Adambar - I", "d": "590", "t": "Nannilam", "n": 271},
        {"code": "638059", "name": "Adambar - I", "d": "733", "t": "Shenkottai", "n": 1},
        {"code": "TNgovt_pri:08013", "name": "bad", "d": "577", "t": "", "n": 1},
        {"code": "TN3112is_active: 1\n098", "name": "bad2", "d": "577", "t": "", "n": 1},
    ]
    clean, primary_d, all_d = parcel_store.clean_village_index(rows)
    assert [r["code"] for r in clean] == ["638059"]
    assert clean[0]["d"] == "590"
    assert primary_d["638059"] == "590"
    assert all_d["638059"] == ["590", "733"]


def test_point_in_plot_stays_inside_concave_polygon():
    # L-shaped polygon whose geometric centroid lies outside the polygon body.
    concave = Polygon([(0, 0), (10, 0), (10, 1), (1, 1), (1, 10), (0, 10), (0, 0)])
    assert not concave.covers(concave.centroid)
    pt = map_app._point_in_plot(concave)
    assert concave.covers(pt)


def test_default_max_districts_raised():
    assert parcel_store.DEFAULT_MAX_DISTRICTS >= 6


def test_api_contract_unknown_api_404_and_parcels_labels_and_district_filter(monkeypatch):
    from test_map_api_baseline import _serve_stack

    for name, layer in fixture_layers().items():
        monkeypatch.setattr(map_app, name, layer)
    gen = _serve_stack(map_app)
    s = next(gen)
    try:
        code, body, hdrs = get(s["base"], "/api/survey-number")
        assert code == 404
        assert hdrs["Content-Type"].startswith("application/json")
        assert "Unknown API endpoint" in json.loads(body)["detail"]

        code, body_plain, _ = get(s["base"], "/api/parcels?bbox=78.745,10.507,78.749,10.511")
        assert code == 200
        feats_plain = json.loads(body_plain)["features"]
        assert feats_plain and "lbl" not in feats_plain[0]["properties"]

        code, body_lbl, _ = get(s["base"], "/api/parcels?bbox=78.745,10.507,78.749,10.511&labels=1")
        assert code == 200
        feats_lbl = json.loads(body_lbl)["features"]
        assert feats_lbl and feats_lbl[0]["properties"]["lbl"] == feats_lbl[0]["properties"]["s"]

        code, body_dist, _ = get(s["base"], "/api/villages?q=vilathu&district=NoSuchDistrict")
        assert code == 200 and json.loads(body_dist) == []

        code, body_phon, _ = get(s["base"], "/api/villages?all=1&q=sempakka")
        assert code == 200
        names_phon = {v["name"] for v in json.loads(body_phon)}
        assert "Vilathuppatti" not in names_phon

        # Phonetic & extra-places search unit check (in full statewide mode when loaded)
        if map_app.REG.mode == "statewide":
            semb_hits = map_app.search_places("sembakka")
            assert any(v["name"] == "Sembakkam" and v["taluk"] == "Tambaram" for v in semb_hits)
            assert any(v["name"] == "Sembakkam" and v["taluk"] == "Tambaram" for v in map_app.search_places("sempakkam"))
            assert any(v["name"] == "Sembakkam" and v["taluk"] == "Tiruporur" for v in semb_hits)
            for must_find in ("Selaiyur", "Adyar", "Korattur", "Adambakkam", "Saravanampatti"):
                assert any(v["name"] == must_find for v in map_app.search_places(must_find)), must_find
            assert any(v["name"] == "Kattankolathur" for v in map_app.search_places("Kattankulathur"))
            assert any(v["name"] == "Udumalaipettai" for v in map_app.search_places("Udumalpet"))
            assert any("Thomas Mount" in v["name"] for v in map_app.search_places("Saint Thomas Mount"))
            assert any(v["name"] == "Anna Nagar" and v["district"] == "Madurai"
                       for v in map_app.search_places("anna nagar madurai"))
            assert all("is_active" not in v["name"] and "\n" not in v["name"]
                       for v in map_app.search_places("Udumal"))
            assert all(":" not in v.get("taluk", "") for v in map_app.search_places("Thazhakudy"))

        # Security & HTTP robustness checks
        bridge = _targets.load("bridge")
        assert bridge.rejection("GET", "tngis", "file/..") is not None
        assert bridge.rejection("GET", "tngis", "file/.hidden") is not None
        assert bridge.rejection("GET", "tngis", "file/ok_1.pdf") is None

        import os
        assert map_app.PooledHTTPServer.allow_reuse_address is (os.name != "nt")

        status_bad_len, _, _ = get(s["base"], "/api/docs/ec/start-search", method="POST", body=b"{}")
        # urllib sends valid Content-Length; test raw invalid Content-Length via socket if needed -> verify direct helper
        import socket as _sock
        host, port_s = s["base"].replace("http://", "").split(":")
        with _sock.create_connection((host, int(port_s)), timeout=5) as c:
            c.sendall(b"POST /api/docs/ec/start-search HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\nConnection: close\r\n\r\n")
            resp = c.recv(256).decode("utf-8", errors="ignore")
        assert "400" in resp
    finally:
        gen.close()
        with map_app.REG.lock:
            map_app.REG.loaded.clear()
