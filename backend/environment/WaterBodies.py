import json, os

import shapely
from shapely.geometry import shape

from .constants import LOOK_M, NEAR_M
from .deg import _deg
from .m_per_deg import _m_per_deg


class WaterBodies:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "water_bodies.geojson")
        self.geoms, self.props, self.tree, self.source = [], [], None, ""
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            fc = json.load(f)
        self.source = fc.get("source") or "OpenStreetMap water features"
        for ft in fc.get("features", []):
            try:
                g = shapely.make_valid(shape(ft["geometry"]))
            except Exception:
                continue
            if g.is_empty:
                continue
            self.geoms.append(g)
            self.props.append(ft.get("properties") or {})
        if self.geoms:
            self.tree = shapely.STRtree(self.geoms)

    def stats(self):
        return f"{len(self.geoms):,} water features" if self.tree else "not loaded (run tools/build_water.py)"

    def check(self, g):
        if not self.tree:
            return {"status": "not_loaded", "note": "Water body data is not loaded on this server (tools/build_water.py)."}
        lat = g.centroid.y
        a_lat, a_lon = _m_per_deg(lat)
        to_m2 = a_lat * a_lon
        plot_m2 = g.area * to_m2 or 1
        inside, near, nearest = [], [], None
        for j in self.tree.query(g.buffer(_deg(LOOK_M, lat))):
            w, pr = self.geoms[j], self.props[j]
            name = pr.get("name") or ""
            kind = pr.get("kind") or "water body"
            d_m = round(g.distance(w) / _deg(1, lat))
            if w.geom_type in ("Polygon", "MultiPolygon") and g.intersects(w):
                ov = g.intersection(w).area * to_m2
                if ov / plot_m2 >= 0.02:                      # ignore slivers from boundary mismatch
                    inside.append({"name": name, "kind": kind, "overlap_m2": round(ov), "pct": round(100 * ov / plot_m2, 1)})
                    continue
            if d_m <= NEAR_M:
                near.append({"name": name, "kind": kind, "distance_m": d_m})
            if nearest is None or d_m < nearest["distance_m"]:
                nearest = {"name": name, "kind": kind, "distance_m": d_m}
        status = "inside" if inside else "near" if near else "clear"
        return {"status": status, "inside": inside[:5], "near": sorted(near, key=lambda x: x["distance_m"])[:5],
                "nearest": nearest, "near_m": NEAR_M, "source": self.source}
