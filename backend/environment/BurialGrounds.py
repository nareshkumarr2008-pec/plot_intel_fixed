import os

from .deg import _deg
from .load_fc import _load_fc
from .m_per_deg import _m_per_deg


class BurialGrounds:
    """Cemeteries / burial grounds / crematoria from data/burial_grounds.geojson."""
    NEAR_M = 100      # report burial grounds within this distance (local building rules use buffers around them)

    def __init__(self, data_dir):
        self.geoms, self.props, self.tree, self.source = _load_fc(os.path.join(data_dir, "burial_grounds.geojson"))

    def stats(self):
        return f"{len(self.geoms):,} burial grounds" if self.tree else "not loaded (run tools/build_osm_layers.py)"

    def check(self, g):
        if not self.tree:
            return {"status": "not_loaded", "note": "Burial ground data is not loaded on this server (tools/build_osm_layers.py)."}
        lat = g.centroid.y
        a_lat, a_lon = _m_per_deg(lat)
        plot_m2 = g.area * a_lat * a_lon or 1
        inside, near = [], []
        for j in self.tree.query(g.buffer(_deg(self.NEAR_M, lat))):
            b, pr = self.geoms[j], self.props[j]
            item = {"name": pr.get("name", ""), "kind": pr.get("kind", "burial ground")}
            if b.geom_type in ("Polygon", "MultiPolygon") and g.intersects(b):
                ov = g.intersection(b).area * a_lat * a_lon
                if ov / plot_m2 >= 0.02:
                    inside.append({**item, "overlap_m2": round(ov), "pct": round(100 * ov / plot_m2, 1)})
                    continue
            d = round(g.distance(b) / _deg(1, lat))
            if d <= self.NEAR_M:
                near.append({**item, "distance_m": d})
        status = "inside" if inside else "near" if near else "clear"
        return {"status": status, "inside": inside[:3], "near": sorted(near, key=lambda x: x["distance_m"])[:3],
                "near_m": self.NEAR_M, "source": self.source}
