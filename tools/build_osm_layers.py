"""Build the burial ground and HT power line layers for the districts loaded in PlotChoice.

  python tools/build_osm_layers.py            # both layers, from OpenStreetMap (needs internet)
  python tools/build_osm_layers.py burial     # only burial grounds
  python tools/build_osm_layers.py power      # only power lines

Writes data/burial_grounds.geojson and data/power_lines.geojson. Restart the map server after.
Source: OpenStreetMap contributors (ODbL). Coverage is good for big cemeteries and transmission
lines, weaker for small village burial grounds and 11 kV lines – the A-Register is the official
record for burial grounds (மயானம் / சுடுகாடு).
"""
import json, os, sys

import shapely
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_water import DATA, district_boxes, overpass_query   # noqa: E402

LAYERS = {
    "burial": {
        "out": "burial_grounds.geojson",
        "query": """
  way["landuse"="cemetery"]({bb}); relation["landuse"="cemetery"]({bb});
  way["amenity"="grave_yard"]({bb}); relation["amenity"="grave_yard"]({bb}); node["amenity"="grave_yard"]({bb});
  way["amenity"="crematorium"]({bb}); node["amenity"="crematorium"]({bb});""",
        "source": "OpenStreetMap contributors (ODbL) – cemeteries, burial grounds, crematoria",
    },
    "power": {
        "out": "power_lines.geojson",
        "query": """
  way["power"="line"]({bb}); way["power"="minor_line"]({bb}); way["power"="cable"]["location"!="underground"]({bb});
  node["power"="tower"]({bb});""",
        "source": "OpenStreetMap contributors (ODbL) – power lines and towers",
    },
}


def _kv(v):
    """'230000;110000' -> 230 (highest, in kV)"""
    best = 0
    for part in str(v or "").replace(",", ";").split(";"):
        try:
            best = max(best, int(float(part.strip())) // 1000)
        except ValueError:
            pass
    return best


def features(layer, elements):
    out = []
    for el in elements:
        tags = el.get("tags", {})
        g = None
        try:
            if el["type"] == "node":
                g = Point(el["lon"], el["lat"])
            elif el["type"] == "way" and "geometry" in el:
                pts = [(p["lon"], p["lat"]) for p in el["geometry"]]
                if layer == "burial" and len(pts) >= 4 and pts[0] == pts[-1]:
                    g = Polygon(pts)
                elif len(pts) > 1:
                    g = LineString(pts)
            elif el["type"] == "relation":
                outers = [Polygon([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in el.get("members", [])
                          if m.get("role") == "outer" and len(m.get("geometry", [])) >= 4
                          and m["geometry"][0] == m["geometry"][-1]]
                g = unary_union(outers) if outers else None
        except Exception:
            g = None
        if g is None or g.is_empty:
            continue
        if layer == "burial":
            kind = "crematorium" if tags.get("amenity") == "crematorium" else "burial ground"
            props = {"name": tags.get("name:en") or tags.get("name") or "", "kind": kind}
        else:
            if tags.get("power") == "tower":
                props = {"kind": "tower", "kv": 0, "name": ""}
            else:
                kv = _kv(tags.get("voltage"))
                props = {"kind": "line" if tags.get("power") == "line" else "minor line", "kv": kv,
                         "name": tags.get("name") or tags.get("operator") or ""}
        props["osm"] = f"{el['type']}/{el['id']}"
        out.append({"type": "Feature", "properties": props,
                    "geometry": mapping(shapely.set_precision(shapely.make_valid(g), 1e-6))})
    return out


def build(layer):
    spec = LAYERS[layer]
    feats, seen = [], set()
    for code, bbox in district_boxes().items():
        print(f"[{layer}] district {code}: asking OpenStreetMap…")
        for ft in features(layer, overpass_query(spec["query"], bbox)):
            if ft["properties"]["osm"] not in seen:
                seen.add(ft["properties"]["osm"])
                feats.append(ft)
        print(f"  total so far: {len(feats):,}")
    path = os.path.join(DATA, spec["out"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": feats, "source": spec["source"]}, f, ensure_ascii=False)
    print(f"Wrote {len(feats):,} features to {path}")


def main():
    wanted = sys.argv[1:] or list(LAYERS)
    for layer in wanted:
        if layer not in LAYERS:
            raise SystemExit(f"Unknown layer '{layer}'. Use: {', '.join(LAYERS)}")
        build(layer)
    print("Done. Restart the map server.")


if __name__ == "__main__":
    main()