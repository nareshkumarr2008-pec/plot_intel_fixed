"""Build every OpenStreetMap layer for PlotChoice from a downloaded .osm.pbf file – no Overpass servers.

  1. Download South India from Geofabrik (about 530 MB, updated daily):
       https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf
  2. pip install osmium
  3. python tools/build_osm_from_pbf.py C:\\Users\\you\\Downloads\\southern-zone-latest.osm.pbf

Options:
  --all          keep the whole of Tamil Nadu (default: only the districts loaded on the map)
  --low-memory   keep node positions in a temporary file instead of RAM (slower, for 8 GB laptops)

Writes the same files the Overpass tools write, so nothing else changes:
  data/amenities.geojson      schools, colleges, hospitals, clinics, bus stands, railway / metro stations,
                              airports, IT parks, rail & metro lines, industrial areas, landfills, NH intersections
  data/water_bodies.geojson   lakes, tanks, ponds, reservoirs, wetlands, rivers, canals
  data/burial_grounds.geojson cemeteries, burial grounds, crematoria
  data/power_lines.geojson    power lines and towers
Re-run monthly with a fresh download to stay current. Takes about 10–30 minutes.
"""
import argparse
import json
import os
import sys
import time

import shapely
from shapely import wkb as shp_wkb
from shapely.geometry import mapping

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_osm_layers import AREA_CATS, _category, _kv, nh_intersections   # noqa: E402
from build_water import DATA, KINDS, district_boxes                         # noqa: E402

try:
    import osmium
except ImportError:
    raise SystemExit("Install the OpenStreetMap reader first:  python -m pip install osmium")

TN_BOX = (76.0, 7.9, 80.6, 13.7)
LINE_CATS = {"rail_line", "metro_line"}


def _water_kind(t):
    return KINDS.get(t.get("water") or t.get("waterway") or t.get("landuse") or t.get("natural"), "water body")


def _is_water_area(t):
    return t.get("natural") in ("water", "wetland") or t.get("landuse") in ("reservoir", "basin")


def _is_burial(t):
    return t.get("landuse") == "cemetery" or t.get("amenity") in ("grave_yard", "crematorium")


class Collector(osmium.SimpleHandler):
    def __init__(self, boxes):
        super().__init__()
        self.boxes = boxes                    # list of (w, s, e, n)
        self.wkb = osmium.geom.WKBFactory()
        self.out = {"amenities": [], "water": [], "burial": [], "power": []}
        self.n = 0
        self.t0 = time.time()

    # ---------------- helpers
    def _inside(self, g):
        b = g.bounds
        return any(b[2] >= w and b[0] <= e and b[3] >= s and b[1] <= n for w, s, e, n in self.boxes)

    def _add(self, layer, g, props):
        if g is None or g.is_empty or not self._inside(g):
            return
        g = shapely.set_precision(shapely.make_valid(g), 1e-6)
        self.out[layer].append({"type": "Feature", "geometry": mapping(g), "properties": props})

    def _tick(self):
        self.n += 1
        if self.n % 2_000_000 == 0:
            print(f"  … {self.n / 1e6:.0f} M objects read ({time.time() - self.t0:.0f} s); kept "
                  + ", ".join(f"{k} {len(v):,}" for k, v in self.out.items()), flush=True)

    # ---------------- nodes: points (schools, stations, towers, …)
    def node(self, n):
        self._tick()
        if not n.tags:
            return
        t = dict(n.tags)
        lon, lat = n.location.lon, n.location.lat
        if not any(w <= lon <= e and s <= lat <= nn for w, s, e, nn in self.boxes):
            return
        g = shapely.Point(lon, lat)
        cat = _category(t)
        if cat and cat not in LINE_CATS:
            self._add("amenities", g, {"cat": cat, "name": t.get("name:en") or t.get("name", ""), "osm": f"node/{n.id}"})
        if t.get("power") == "tower":
            self._add("power", g, {"kind": "tower", "kv": 0, "name": "", "osm": f"node/{n.id}"})
        if t.get("amenity") in ("grave_yard", "crematorium"):
            self._add("burial", g, {"kind": "crematorium" if t.get("amenity") == "crematorium" else "burial ground",
                                    "name": t.get("name:en") or t.get("name", ""), "osm": f"node/{n.id}"})

    # ---------------- ways: lines only (rivers, canals, power lines, railways); areas come via area()
    def way(self, w):
        self._tick()
        t = dict(w.tags)
        wanted = (t.get("waterway") in ("river", "canal", "stream", "drain")
                  or t.get("power") in ("line", "minor_line")
                  or (t.get("power") == "cable" and t.get("location") != "underground")
                  or (t.get("railway") == "rail" and t.get("usage") in ("main", "branch"))
                  or t.get("railway") == "subway")
        if not wanted:
            return
        try:
            g = shp_wkb.loads(self.wkb.create_linestring(w), hex=True)
        except Exception:
            return
        name = t.get("name:en") or t.get("name", "")
        if t.get("waterway"):
            self._add("water", g, {"name": name, "kind": _water_kind(t), "osm": f"way/{w.id}"})
        elif t.get("power"):
            kv = _kv(t.get("voltage"))
            self._add("power", g, {"kind": "line" if t.get("power") == "line" else "minor line", "kv": kv,
                                   "name": t.get("name") or t.get("operator") or "", "osm": f"way/{w.id}"})
        else:
            self._add("amenities", g, {"cat": "metro_line" if t.get("railway") == "subway" else "rail_line",
                                       "name": name, "osm": f"way/{w.id}"})

    # ---------------- areas: closed ways and multipolygon relations
    def area(self, a):
        t = dict(a.tags)
        cat = _category(t)
        water, burial = _is_water_area(t), _is_burial(t)
        if not (cat or water or burial):
            return
        try:
            g = shp_wkb.loads(self.wkb.create_multipolygon(a), hex=True)
        except Exception:
            return
        oid = f"{'way' if a.from_way() else 'relation'}/{a.orig_id()}"
        name = t.get("name:en") or t.get("name", "")
        if cat and cat not in LINE_CATS:
            self._add("amenities", g if cat in AREA_CATS else g.representative_point(), {"cat": cat, "name": name, "osm": oid})
        if water:
            self._add("water", g, {"name": name, "kind": _water_kind(t), "osm": oid})
        if burial:
            self._add("burial", g, {"kind": "crematorium" if t.get("amenity") == "crematorium" else "burial ground",
                                    "name": name, "osm": oid})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pbf", help="the downloaded .osm.pbf file (e.g. southern-zone-latest.osm.pbf)")
    ap.add_argument("--all", action="store_true", help="keep all of Tamil Nadu, not only the loaded districts")
    ap.add_argument("--low-memory", action="store_true", help="node positions on disk instead of RAM")
    a = ap.parse_args()
    if not os.path.isfile(a.pbf):
        raise SystemExit(f"File not found: {a.pbf}")

    boxes = [TN_BOX] if a.all else [tuple(b) for b in district_boxes().values()]
    # airports are few and often outside a district box: keep them for all of Tamil Nadu
    print(f"Reading {a.pbf} ({os.path.getsize(a.pbf) / 1e6:.0f} MB) for "
          f"{'all of Tamil Nadu' if a.all else f'{len(boxes)} loaded district(s)'} – this takes 10–30 minutes…", flush=True)
    h = Collector(boxes + ([] if a.all else [TN_BOX]))       # TN box too, so airports anywhere in TN are kept…
    idx = f"sparse_file_array,{os.path.join(DATA, '_osm_nodes.idx')}" if a.low_memory else "flex_mem"
    t0 = time.time()
    h.apply_file(a.pbf, locations=True, idx=idx)
    if a.low_memory:
        try:
            os.remove(os.path.join(DATA, "_osm_nodes.idx"))
        except OSError:
            pass
    print(f"Read in {time.time() - t0:.0f} s.", flush=True)

    if not a.all:   # …but everything except airports only inside the loaded districts
        def in_districts(ft):
            b = shapely.geometry.shape(ft["geometry"]).bounds
            return any(b[2] >= w and b[0] <= e and b[3] >= s and b[1] <= n for w, s, e, n in boxes)
        h.out = {k: [ft for ft in v if (k == "amenities" and ft["properties"].get("cat") == "airport") or in_districts(ft)]
                 for k, v in h.out.items()}

    src = f"OpenStreetMap contributors (ODbL) – {os.path.basename(a.pbf)} ({time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(a.pbf)))})"
    files = {"amenities": ("amenities.geojson", h.out["amenities"] + nh_intersections()),
             "water": ("water_bodies.geojson", h.out["water"]),
             "burial": ("burial_grounds.geojson", h.out["burial"]),
             "power": ("power_lines.geojson", h.out["power"])}
    for key, (name, feats) in files.items():
        with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": feats, "source": src}, f, ensure_ascii=False)
        extra = ""
        if key == "amenities":
            counts = {}
            for ft in feats:
                counts[ft["properties"]["cat"]] = counts.get(ft["properties"]["cat"], 0) + 1
            extra = " (" + ", ".join(f"{k} {v:,}" for k, v in sorted(counts.items())) + ")"
        print(f"Wrote {len(feats):,} features to data/{name}{extra}")
    print("Done. Restart the map server.")


if __name__ == "__main__":
    main()