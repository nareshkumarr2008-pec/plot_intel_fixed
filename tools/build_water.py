"""Build data/water_bodies.geojson for the districts loaded in PlotChoice.

  python tools/build_water.py                      # from OpenStreetMap (Overpass API), needs internet
  python tools/build_water.py --from tngis.geojson # use a water bodies layer you already have
                                                   # (e.g. TNGIS / TN-WRIMS export, GeoJSON in lon/lat)

OpenStreetMap has most tanks (eri), ponds (kulam), lakes, reservoirs, rivers and canals,
but small or dry tanks can be missing. The TNGIS water bodies layer is the official one;
use --from when TNGIS / TNeGA share it.
"""
import argparse, json, os, ssl, sys, time, urllib.parse, urllib.request

import pyarrow.parquet as pq
import shapely
from shapely.geometry import LineString, Polygon, mapping, shape
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(DATA, "water_bodies.geojson")
OVERPASS = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")

KINDS = {"reservoir": "reservoir", "lake": "lake", "pond": "pond / kulam", "basin": "tank / basin",
         "river": "river", "canal": "canal", "stream": "stream / odai", "drain": "drain / channel",
         "oxbow": "lake", "lagoon": "lagoon", "wetland": "wetland"}


def district_boxes():
    """One bounding box per loaded district (keeps each Overpass request small)."""
    t = pq.read_table(os.path.join(DATA, "parcels.parquet"), columns=["lgd_district_code", "geometry"])
    codes = t.column("lgd_district_code").to_pylist()
    geoms = shapely.from_wkb(t.column("geometry").to_pylist())
    boxes = {}
    for c, g in zip(codes, geoms):
        b = g.bounds
        o = boxes.get(c)
        boxes[c] = b if not o else (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
    return boxes


WATER_QUERY = """
  way["natural"="water"]({bb}); relation["natural"="water"]({bb});
  way["landuse"="reservoir"]({bb}); way["landuse"="basin"]({bb});
  way["natural"="wetland"]({bb});
  way["waterway"~"^(river|canal|stream|drain)$"]({bb});"""


def overpass(bbox):
    return overpass_query(WATER_QUERY, bbox)


def overpass_query(body, bbox):
    """Run one Overpass query; body uses {bb} for the bounding box. Shared with build_osm_layers.py."""
    w, s, e, n = bbox
    q = "[out:json][timeout:300];\n(" + body.replace("{bb}", f"{s},{w},{n},{e}") + "\n);\nout geom;"
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "PlotChoice-water-builder"})
    try:                                    # check certificates with the computer's own store, like the browser
        import truststore
        ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        ctx = ssl.create_default_context()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=400, context=ctx) as r:
                return json.load(r)["elements"]
        except Exception as e:  # noqa: BLE001
            print(f"  Overpass busy ({e}); retrying in 20 s…")
            time.sleep(20)
    raise SystemExit("Overpass API did not answer. Try again later, or set OVERPASS_URL to another server.")


def to_features(elements):
    feats = []
    for el in elements:
        tags = el.get("tags", {})
        kind = KINDS.get(tags.get("water") or tags.get("waterway") or tags.get("landuse") or tags.get("natural"), "water body")
        name = tags.get("name:en") or tags.get("name") or ""
        g = None
        try:
            if el["type"] == "way" and "geometry" in el:
                pts = [(p["lon"], p["lat"]) for p in el["geometry"]]
                if tags.get("waterway") and tags["waterway"] != "riverbank":
                    g = LineString(pts) if len(pts) > 1 else None
                elif len(pts) >= 4 and pts[0] == pts[-1]:
                    g = Polygon(pts)
            elif el["type"] == "relation":
                outers = [Polygon([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in el.get("members", [])
                          if m.get("role") == "outer" and len(m.get("geometry", [])) >= 4
                          and m["geometry"][0] == m["geometry"][-1]]
                g = unary_union(outers) if outers else None
        except Exception:
            g = None
        if g is None or g.is_empty:
            continue
        g = shapely.make_valid(g)
        feats.append({"type": "Feature", "properties": {"name": name, "kind": kind, "osm": f"{el['type']}/{el['id']}"},
                      "geometry": mapping(shapely.set_precision(g, 1e-6))})
    return feats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", help="existing water bodies GeoJSON (lon/lat) to use instead of OSM")
    a = ap.parse_args()
    if a.src:
        with open(a.src, encoding="utf-8") as f:
            fc = json.load(f)
        for ft in fc.get("features", []):
            pr = ft.setdefault("properties", {})
            pr.setdefault("name", pr.get("NAME") or pr.get("Name") or pr.get("tank_name") or "")
            pr.setdefault("kind", pr.get("TYPE") or pr.get("type") or "water body")
            shape(ft["geometry"])                        # fails loudly on a broken file
        fc["source"] = f"Water bodies layer from {os.path.basename(a.src)}"
    else:
        feats, seen = [], set()
        for code, bbox in district_boxes().items():
            print(f"District {code}: asking OpenStreetMap for water features in {tuple(round(x, 3) for x in bbox)}…")
            for ft in to_features(overpass(bbox)):
                if ft["properties"]["osm"] not in seen:
                    seen.add(ft["properties"]["osm"])
                    feats.append(ft)
            print(f"  total so far: {len(feats):,}")
        fc = {"type": "FeatureCollection", "features": feats,
              "source": "OpenStreetMap contributors (ODbL) – water, reservoirs, rivers, canals"}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False)
    print(f"Wrote {len(fc['features']):,} water features to {OUT}. Restart the map server.")


if __name__ == "__main__":
    sys.exit(main())