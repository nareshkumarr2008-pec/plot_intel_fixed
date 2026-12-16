"""TNGIS layers: the shapefile reader, the build tool, and the zones, local bodies and water merge on the map server.
Each test writes its own small shapefile or GeoJSON into a temporary folder, so none needs a TNGIS download."""
import io
import json
import math
import struct
import sys
import zipfile

import _targets
import pytest
from environment import LocalBodies, TngisZones, WaterBodies, _m_per_deg_geodetic, merge_water
from shapely.geometry import Point, box, mapping

sys.path.insert(0, str(_targets.REPO / "tools"))
import build_tngis_layers as btl  # noqa: E402
import shapefile_read as shp  # noqa: E402

LAT0, LON0 = 12.9, 80.1


def pt(east, north):
    ky, kx = _m_per_deg_geodetic(LAT0)
    return LON0 + east / kx, LAT0 + north / ky


def rect(w, s, e, n):
    return box(*pt(w, s), *pt(e, n))


PLOT = rect(-50, -50, 50, 50)


# --- a minimal shapefile writer for the tests (polygons and points, one text field) ---

def _ring(coords, clockwise):
    pts = list(coords)
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:]))
    return pts[::-1] if (area > 0) == clockwise else pts      # shapefile: outer rings clockwise, holes counter-clockwise


def _polygon_record(poly):
    rings = [_ring(poly.exterior.coords, True)] + [_ring(h.coords, False) for h in poly.interiors]
    pts = [p for r in rings for p in r]
    idx, n = [], 0
    for r in rings:
        idx.append(n)
        n += len(r)
    x0, y0, x1, y1 = poly.bounds
    body = struct.pack("<i4d2i", 5, x0, y0, x1, y1, len(rings), len(pts)) + struct.pack(f"<{len(idx)}i", *idx)
    return body + b"".join(struct.pack("<2d", *p) for p in pts)


def _shp(records):
    out = b""
    for i, body in enumerate(records, 1):
        out += struct.pack(">2i", i, len(body) // 2) + body
    header = struct.pack(">7i", 9994, 0, 0, 0, 0, 0, (100 + len(out)) // 2) + struct.pack("<2i", 1000, 5) + b"\0" * 64
    return header + out


def _dbf(fields, rows):
    width = max(len(v.encode()) for r in rows for v in r) + 1
    head = struct.pack("<4BIHH20x", 3, 126, 1, 1, len(rows), 32 + 32 * len(fields) + 1, 1 + width * len(fields))
    fdesc = b"".join(f.encode().ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([width, 0]) + b"\0" * 14 for f in fields)
    body = b"".join(b" " + b"".join(v.encode().ljust(width) for v in r) for r in rows)
    return head + fdesc + b"\r" + body + b"\x1a"


def zip_layer(path, field, polys_and_names, stem="layer"):
    """A zipped shapefile of polygons. `field` is a field name, or several: then each name is a tuple of values."""
    fields = (field,) if isinstance(field, str) else field
    rows = [(n,) if isinstance(n, str) else n for _, n in polys_and_names]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(stem + ".shp", _shp([_polygon_record(g) for g, _ in polys_and_names]))
        z.writestr(stem + ".dbf", _dbf(fields, rows))
        z.writestr(stem + ".cpg", "UTF-8")


# --- shapefile reader ---

def test_reader_keeps_polygons_holes_and_attributes(tmp_path):
    donut = rect(-100, -100, 100, 100).difference(rect(-20, -20, 20, 20))
    zip_layer(tmp_path / "x.zip", "tank_name", [(donut, "Periya Eri"), (rect(300, 0, 400, 100), "Chinna Kulam")])
    recs = shp.read_zip(str(tmp_path / "x.zip"))
    assert [r["tank_name"] for _, r in recs] == ["Periya Eri", "Chinna Kulam"]
    g = recs[0][0]
    assert g.geom_type == "Polygon" and len(g.interiors) == 1
    assert g.area == pytest.approx(donut.area, rel=1e-9)
    assert not g.contains(Point(*pt(0, 0)))                    # the hole is a hole


UTM44 = ('PROJCS["WGS_1984_UTM_Zone_44N",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,'
         '298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
         'PARAMETER["False_Easting",500000.0],PARAMETER["False_Northing",0.0],PARAMETER["Central_Meridian",81.0],'
         'PARAMETER["Scale_Factor",0.9996],PARAMETER["Latitude_Of_Origin",0.0],UNIT["Meter",1.0]]')


def _meridian_arc(phi):
    a, e2 = shp.A, shp.E2
    return a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * phi
                - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * phi)
                + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * phi) - (35 * e2 ** 3 / 3072) * math.sin(6 * phi))


def _lonlat_to_utm44(lon, lat):
    """Snyder's forward series (USGS PP 1395, p. 61), written out separately from the reader's inverse."""
    k0, ep2, phi = 0.9996, shp.EP2, math.radians(lat)
    n = shp.A / math.sqrt(1 - shp.E2 * math.sin(phi) ** 2)
    t, c, a = math.tan(phi) ** 2, ep2 * math.cos(phi) ** 2, math.radians(lon - 81) * math.cos(phi)
    x = k0 * n * (a + (1 - t + c) * a ** 3 / 6 + (5 - 18 * t + t ** 2 + 72 * c - 58 * ep2) * a ** 5 / 120) + 500000
    y = k0 * (_meridian_arc(phi) + n * math.tan(phi) * (a ** 2 / 2 + (5 - t + 9 * c + 4 * c ** 2) * a ** 4 / 24
                                                        + (61 - 58 * t + t ** 2 + 600 * c - 330 * ep2) * a ** 6 / 720))
    return x, y


@pytest.mark.parametrize("lon, lat", [(81.0, 0.0), (81.0, 13.0), (80.27, 13.08), (77.72, 8.68), (76.86, 11.42)])
def test_utm_44n_grid_to_longitude_latitude(lon, lat):
    import numpy as np
    (got,) = shp.tm_to_lonlat(np.array([_lonlat_to_utm44(lon, lat)]), shp.tm_params(UTM44))
    assert got[0] == pytest.approx(lon, abs=1e-6) and got[1] == pytest.approx(lat, abs=1e-6)     # about 0.1 m


def test_central_meridian_northing_is_the_meridian_arc():
    import numpy as np
    north = 0.9996 * _meridian_arc(math.radians(13))
    assert north == pytest.approx(1437135.72, abs=0.01)
    (got,) = shp.tm_to_lonlat(np.array([[500000.0, north]]), shp.tm_params(UTM44))
    assert got[0] == pytest.approx(81.0, abs=1e-9) and got[1] == pytest.approx(13.0, abs=1e-7)


def test_reader_refuses_a_projection_it_cannot_convert():
    assert shp.tm_params('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984"]]') is None
    with pytest.raises(ValueError):
        shp.tm_params('PROJCS["Kalianpur_1975_UTM_Zone_44N",GEOGCS["GCS_Kalianpur_1975"],PROJECTION["Lambert"]]')


def test_reader_reads_points():
    body = struct.pack("<i2d", 1, LON0, LAT0)
    (g,) = shp.read_shp(_shp([body]))
    assert (g.x, g.y) == (LON0, LAT0)


# --- build tool ---

def test_build_writes_kind_name_and_source(tmp_path, monkeypatch):
    src, data = tmp_path / "src", tmp_path / "data"
    src.mkdir()
    data.mkdir()
    monkeypatch.setattr(btl, "SRC", str(src))
    monkeypatch.setattr(btl, "DATA", str(data))
    zip_layer(src / "Reserve_Forest.zip", "rf_name", [(rect(0, 0, 100, 100), "Vandalur_RF")])
    (src / "manifest.json").write_text(json.dumps([{"name": "Reserve_Forest", "last_modified": "Tue, 13 May 2025 10:00:00 GMT"}]))
    assert btl.build("tngis_zones.geojson", btl.OUTPUTS["tngis_zones.geojson"], btl._manifest())
    fc = json.loads((data / "tngis_zones.geojson").read_text(encoding="utf-8"))
    assert fc["layers"] == ["Reserve_Forest"] and fc["date"] == "2025-05-13" and "TNeGA" in fc["terms"]
    assert fc["features"][0]["properties"] == {"kind": "reserve_forest", "name": "Vandalur RF", "label": "Reserve forest"}


def test_build_with_no_layer_downloaded_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(btl, "SRC", str(tmp_path))
    monkeypatch.setattr(btl, "DATA", str(tmp_path))
    assert btl.build("tngis_water.geojson", btl.OUTPUTS["tngis_water.geojson"], {}) is False
    assert not (tmp_path / "tngis_water.geojson").exists()


# --- map server ---

def write_fc(tmp_path, name, *feats, **meta):
    fc = {"type": "FeatureCollection", "source": "TNGIS (tngis.tn.gov.in)", "date": "2025-05-13", **meta,
          "features": [{"type": "Feature", "geometry": mapping(g), "properties": p} for g, p in feats]}
    (tmp_path / name).write_text(json.dumps(fc), encoding="utf-8")


def test_reserve_forest_on_the_plot_and_next_to_it(tmp_path):
    write_fc(tmp_path, "tngis_zones.geojson", (rect(0, -200, 300, 200), {"kind": "reserve_forest", "name": "Vandalur RF"}))
    Z = TngisZones(str(tmp_path))
    on = Z.check(PLOT, "reserve_forest")
    assert on["status"] == "inside" and on["inside"][0]["name"] == "Vandalur RF"
    assert on["approximate"] is False and on["dataset_date"] == "2025-05-13"
    beside = Z.check(rect(-200, -50, -60, 50), "reserve_forest")
    assert beside["status"] == "near" and beside["near"][0]["distance_m"] == 60


def test_area_rules_are_on_the_plot_or_clear(tmp_path):
    write_fc(tmp_path, "tngis_zones.geojson", (rect(500, 500, 900, 900), {"kind": "haca", "name": "Kotagiri"}),
             (rect(-300, -300, 300, 300), {"kind": "sipcot", "name": "Irungattukottai"}))
    Z = TngisZones(str(tmp_path))
    assert Z.check(PLOT, "haca")["status"] == "clear"
    assert Z.check(PLOT, "sipcot")["status"] == "inside"
    assert Z.check(rect(500, 0, 600, 100), "sipcot")["status"] == "near"          # 200 m from the estate


def test_zones_not_built_say_so(tmp_path):
    r = TngisZones(str(tmp_path)).check(PLOT, "eco_zone")
    assert r["status"] == "not_loaded" and "build_tngis_layers.py" in r["note"]


def test_local_body_prefers_the_urban_body_and_reads_cumta(tmp_path):
    write_fc(tmp_path, "tngis_local_bodies.geojson",
             (rect(-5000, -5000, 5000, 5000), {"kind": "village_panchayat", "name": "Padappai"}),
             (rect(-1000, -1000, 1000, 1000), {"kind": "town_panchayat", "name": "Mangadu"}),
             (rect(-90000, -90000, 90000, 90000), {"kind": "cumta", "name": "CUMTA"}))
    L = LocalBodies(str(tmp_path))
    r = L.check(PLOT)
    assert (r["status"], r["kind"], r["name"], r["ward"], r["cumta"]) == ("ok", "town_panchayat", "Mangadu", "", True)
    far = L.check(rect(200000, 0, 200100, 100))
    assert far["status"] == "not_mapped" and far["cumta"] is False
    assert LocalBodies(str(tmp_path / "none")).check(PLOT) == {"status": "not_loaded"}


def test_water_from_tngis_and_osm_is_merged(tmp_path):
    write_fc(tmp_path, "tngis_water.geojson", (rect(-100, 0, 100, 200), {"kind": "tank", "name": "Periya Eri"}))
    write_fc(tmp_path, "water_bodies.geojson", (rect(80, -10, 120, 10), {"kind": "pond", "name": ""}),
             source="OpenStreetMap water features")
    t = WaterBodies(str(tmp_path), "tngis_water.geojson", "TNGIS water bodies", "tools/build_tngis_layers.py")
    o = WaterBodies(str(tmp_path))
    r = merge_water(t.check(PLOT), o.check(PLOT))
    assert r["status"] == "inside" and r["inside"][0]["name"] == "Periya Eri"
    assert r["near"][0]["kind"] == "pond" and r["near"][0]["distance_m"] == 30
    assert r["source"] == "TNGIS (tngis.tn.gov.in) and OpenStreetMap water features"


def test_water_without_tngis_is_the_osm_answer(tmp_path):
    write_fc(tmp_path, "water_bodies.geojson", (rect(80, -10, 120, 10), {"kind": "pond"}), source="OSM")
    t = WaterBodies(str(tmp_path), "tngis_water.geojson", "TNGIS water bodies", "tools/build_tngis_layers.py")
    o = WaterBodies(str(tmp_path))
    assert merge_water(t.check(PLOT), o.check(PLOT)) == {**o.check(PLOT), "source": "OSM"}
    empty = WaterBodies(str(tmp_path / "none"))
    assert merge_water(t.check(PLOT), empty.check(PLOT))["status"] == "not_loaded"


def test_build_takes_the_label_from_a_field_and_skips_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(btl, "SRC", str(tmp_path))
    monkeypatch.setattr(btl, "DATA", str(tmp_path))
    zip_layer(tmp_path / "Protected_Area_Sanctuaries.zip", "status", [(rect(0, 0, 100, 100), "TIGER RESERVE")])
    zip_layer(tmp_path / "River.zip", "discr_l2", [(rect(0, 0, 10, 1000), "River"), (rect(50, 0, 60, 1000), "Coast-line")])
    btl.build("z.geojson", [l for l in btl.OUTPUTS["tngis_zones.geojson"] if l[0] == "Protected_Area_Sanctuaries"], {})
    btl.build("w.geojson", btl.OUTPUTS["tngis_water.geojson"], {})
    z = json.loads((tmp_path / "z.geojson").read_text(encoding="utf-8"))["features"]
    w = json.loads((tmp_path / "w.geojson").read_text(encoding="utf-8"))["features"]
    assert z[0]["properties"]["label"] == "Tiger Reserve"
    assert [f["properties"]["kind"] for f in w] == ["river"]


def test_build_reads_the_urban_body_kind_and_ward(tmp_path, monkeypatch):
    monkeypatch.setattr(btl, "SRC", str(tmp_path))
    monkeypatch.setattr(btl, "DATA", str(tmp_path))
    zip_layer(tmp_path / "Urban_Local_Body_Boundary.zip", ("ulb_name", "ulb_type", "ward_numbe"),
              [(rect(0, 0, 100, 100), ("Mangadu", "Municipality", "008")),
               (rect(200, 0, 300, 100), ("Somewhere", "Cantonment", "001"))])
    btl.build("l.geojson", btl.OUTPUTS["tngis_local_bodies.geojson"], {})
    (f,) = json.loads((tmp_path / "l.geojson").read_text(encoding="utf-8"))["features"]
    assert f["properties"] == {"kind": "municipality", "name": "Mangadu", "label": "", "ward": "8"}
