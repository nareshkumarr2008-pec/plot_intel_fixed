"""ASI monuments and Ramsar wetlands: the build tool's parts and the map server's check. Each test writes its own small
files into a temporary folder, so none needs Wikidata or the full data layers."""
import json
import sys

import _targets
from environment import HeritageZones, _m_per_deg_geodetic
from shapely.geometry import box, mapping

sys.path.insert(0, str(_targets.REPO / "tools"))
import build_heritage_layers as bhl  # noqa: E402

LAT0, LON0 = 12.9, 80.1


def pt(east, north):
    ky, kx = _m_per_deg_geodetic(LAT0)
    return LON0 + east / kx, LAT0 + north / ky


def rect(w, s, e, n):
    return box(*pt(w, s), *pt(e, n))


PLOT = rect(-20, -20, 20, 20)


def feature(geom, **props):
    return {"type": "Feature", "geometry": mapping(geom) if not isinstance(geom, dict) else geom, "properties": props}


def answer(*rows):
    """A Wikidata SPARQL answer: rows of (ASI number, name, (lon, lat) or None)."""
    out = []
    for ref, name, at in rows:
        b = {"item": {"value": f"http://www.wikidata.org/entity/Q{len(out) + 1}"}, "asi": {"value": ref},
             "itemLabel": {"value": name}}
        if at:
            b["coord"] = {"value": f"Point({at[0]} {at[1]})"}
        out.append(b)
    return {"results": {"bindings": out}}


def test_asi_points_keep_national_monuments_with_a_location():
    feats, listed = bhl.asi_points(answer(
        ("N-TN-C1", "Shore Temple", (80.1993, 12.6166)),
        ("N-TN-C1", "Shore Temple", (80.2, 12.6)),           # a second location: the first is kept
        ("N-TN-C2", "Unmapped fort", None),                   # listed, not located
        ("S-TN-9", "State monument", (80.0, 12.0)),           # state monument: not under the AMASR Act
    ))
    assert listed == 2
    assert [f["properties"]["ref"] for f in feats] == ["N-TN-C1"]
    assert feats[0]["geometry"]["coordinates"] == [80.1993, 12.6166]
    assert feats[0]["properties"]["label"] == "ASI monument N-TN-C1"


def test_ramsar_outlines_match_by_exact_name_near_the_site(monkeypatch):
    site = rect(100, -100, 400, 100)
    monkeypatch.setattr(bhl, "RAMSAR", [
        ("Test Bird Sanctuary", "Chengalpattu", "9999", "01-01-2024", 6.0, (LAT0, LON0),
         [("tngis_zones", "sanctuary", ("TEST BS",))]),
        ("Missing Wetland", "Chennai", "9998", "01-01-2024", 1.0, None, []),
    ])
    far = box(LON0 + 1, LAT0 + 1, LON0 + 1.001, LAT0 + 1.001)            # same name, about 150 km away
    layers = {"tngis_zones": [feature(site, kind="sanctuary", name="TEST BS"), feature(far, kind="sanctuary", name="TEST BS"),
                              feature(site, kind="eco_zone", name="TEST BS")],
              "tngis_water": [], "water_bodies": []}
    out, missing = bhl.ramsar_outlines(layers)
    assert missing == ["Missing Wetland"]
    assert len(out) == 1 and out[0]["properties"]["name"] == "Test Bird Sanctuary"
    assert out[0]["properties"]["label"] == "Ramsar wetland no. 9999, designated 01-01-2024"
    assert 5.5 < out[0]["properties"]["outline_ha"] < 6.5                   # only the outline near the site


def write(tmp_path, features, **meta):
    fc = {"type": "FeatureCollection", "source": "test", "date": "2026-12-17", **meta, "features": features}
    (tmp_path / "heritage_zones.geojson").write_text(json.dumps(fc), encoding="utf-8")
    return HeritageZones(str(tmp_path))


def test_check_reports_distance_to_a_monument_and_the_coverage(tmp_path):
    H = write(tmp_path, [feature({"type": "Point", "coordinates": list(pt(0, 80))}, kind="asi_monument", name="Temple",
                                 label="ASI monument N-TN-C1", ref="N-TN-C1")], asi_listed=400, asi_located=260,
              ramsar_listed=20, ramsar_mapped=17, ramsar_not_mapped=["Gulf of Mannar"])
    r = H.check(PLOT, "asi_monument")
    assert r["status"] == "near" and r["near"][0]["name"] == "Temple" and 55 <= r["near"][0]["distance_m"] <= 65
    assert r["near"][0]["kind"] == "ASI monument N-TN-C1"
    assert r["coverage"] == {"listed": 400, "mapped": 260} and r["approximate"] is True
    w = H.check(PLOT, "ramsar")
    assert w["status"] == "clear" and w["coverage"] == {"listed": 20, "mapped": 17} and w["not_mapped"] == ["Gulf of Mannar"]


def test_check_finds_a_plot_inside_a_ramsar_wetland(tmp_path):
    H = write(tmp_path, [feature(rect(-100, -100, 100, 100), kind="ramsar", name="Marsh", label="Ramsar wetland no. 1")])
    r = H.check(PLOT, "ramsar")
    assert r["status"] == "inside" and r["inside"][0]["name"] == "Marsh" and r["inside"][0]["pct"] == 100


def test_not_loaded_without_the_file(tmp_path):
    H = HeritageZones(str(tmp_path))
    assert H.check(PLOT, "asi_monument")["status"] == "not_loaded"
    assert "build_heritage_layers" in H.stats()
