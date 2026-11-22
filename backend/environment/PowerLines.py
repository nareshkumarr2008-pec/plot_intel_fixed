import os

from .corridor_m import _corridor_m
from .deg import _deg
from .load_fc import _load_fc


class PowerLines:
    """HT power lines and towers from data/power_lines.geojson."""
    LOOK_M = 100

    def __init__(self, data_dir):
        self.geoms, self.props, self.tree, self.source = _load_fc(os.path.join(data_dir, "power_lines.geojson"))

    def stats(self):
        n = sum(1 for p in self.props if p.get("kind") != "tower")
        return f"{n:,} power lines" if self.tree else "not loaded (run tools/build_osm_layers.py)"

    def check(self, g):
        if not self.tree:
            return {"status": "not_loaded", "note": "Power line data is not loaded on this server (tools/build_osm_layers.py)."}
        lat = g.centroid.y
        crosses, corridor, near, towers = [], [], [], 0
        for j in self.tree.query(g.buffer(_deg(self.LOOK_M, lat))):
            ln, pr = self.geoms[j], self.props[j]
            if pr.get("kind") == "tower":
                if g.buffer(_deg(5, lat)).contains(ln):
                    towers += 1
                continue
            kv, kind = int(pr.get("kv") or 0), pr.get("kind", "line")
            half = _corridor_m(kind, kv)
            d = round(g.distance(ln) / _deg(1, lat), 1)
            item = {"kind": kind, "kv": kv, "name": pr.get("name", ""), "distance_m": d, "corridor_m": half}
            if g.intersects(ln):
                inside_len = g.intersection(ln).length / _deg(1, lat)
                crosses.append({**item, "length_m": round(inside_len)})
            elif d <= half:
                corridor.append(item)
            elif d <= self.LOOK_M:                 # the index returns candidates by bounding box: keep the real distance only
                near.append(item)
        status = "crosses" if crosses or towers else "corridor" if corridor else "near" if near else "clear"
        key = lambda x: (-x["kv"], x["distance_m"])
        return {"status": status, "crosses": sorted(crosses, key=key)[:3], "corridor": sorted(corridor, key=key)[:3],
                "near": sorted(near, key=lambda x: x["distance_m"])[:3], "towers_on_plot": towers,
                "look_m": self.LOOK_M, "source": self.source}
