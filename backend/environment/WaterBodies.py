import os


from .constants import LOOK_M, NEAR_M
from .deg import _deg, _deg_box
from .load_fc import read_fc_lazy
from .m_per_deg import _m_per_deg

MIN_SHARE = 0.02          # an outline covering less of the plot than this is a boundary mismatch, not an overlap


class WaterBodies:
    """Lakes, tanks, ponds, reservoirs, rivers and canals from data/water_bodies.geojson (OpenStreetMap), or from
    another file of the same shape (data/tngis_water.geojson: the official TNGIS outlines)."""

    def __init__(self, data_dir, file="water_bodies.geojson", source="OpenStreetMap water features",
                 build="tools/build_water.py"):
        # 199k features: kept as WKB and decoded per candidate (619 MB as shapes, ~120 MB this way)
        self.geoms, self.props, self.tree, meta = read_fc_lazy(os.path.join(data_dir, file))
        self.source = meta.get("source") or source
        self.build = build

    def stats(self):
        return f"{len(self.geoms):,} water features" if self.tree else f"not loaded (run {self.build})"

    def check(self, g):
        if not self.tree:
            return {"status": "not_loaded", "note": f"Water body data is not loaded on this server ({self.build})."}
        lat = g.centroid.y
        a_lat, a_lon = _m_per_deg(lat)
        to_m2 = a_lat * a_lon
        plot_m2 = g.area * to_m2 or 1
        one_m = _deg(1, lat)
        inside, near, nearest = [], [], None
        for j in self.tree.query(_deg_box(g, LOOK_M, lat)):
            w, pr = self.geoms[j], self.props[j]
            item = {"name": pr.get("name") or "", "kind": pr.get("kind") or "water body"}
            if w.geom_type in ("Polygon", "MultiPolygon") and g.intersects(w):
                ov = g.intersection(w).area * to_m2
                if ov / plot_m2 >= MIN_SHARE:
                    inside.append({**item, "overlap_m2": round(ov), "pct": round(100 * ov / plot_m2, 1)})
                    continue
            d_m = round(g.distance(w) / one_m)
            if d_m > LOOK_M:              # the index window is a square; keep the real radius only
                continue
            if d_m <= NEAR_M:
                near.append({**item, "distance_m": d_m})
            if nearest is None or d_m < nearest["distance_m"]:
                nearest = {**item, "distance_m": d_m}
        status = "inside" if inside else "near" if near else "clear"
        return {"status": status, "inside": inside[:5], "near": sorted(near, key=lambda x: x["distance_m"])[:5],
                "nearest": nearest, "near_m": NEAR_M, "source": self.source}


_RANK = {"inside": 3, "near": 2, "clear": 1}


def _once(items):
    """Items in order, a named water body listed once (TNGIS maps some reservoirs in two pieces)."""
    seen, out = set(), []
    for x in items:
        key = (x["name"], x["kind"]) if x.get("name") else id(x)
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def merge_water(*results):
    """One water result from several sources (TNGIS first): the worst status, every overlap and nearby water body
    (a lake both sources map can be listed once per source), and the sources that were loaded."""
    loaded = [r for r in results if r.get("status") in _RANK]
    if not loaded:
        return results[-1]                              # the OpenStreetMap answer (its note names the main build)
    by_pct = _once(sorted((x for r in loaded for x in r["inside"]), key=lambda x: -x["pct"]))
    near = _once(sorted((x for r in loaded for x in r["near"]), key=lambda x: x["distance_m"]))
    nearest = min((r["nearest"] for r in loaded if r.get("nearest")), key=lambda x: x["distance_m"], default=None)
    status = max((r["status"] for r in loaded), key=_RANK.get)
    return {"status": status, "inside": by_pct[:5], "near": near[:5], "nearest": nearest, "near_m": loaded[0]["near_m"],
            "source": " and ".join(r["source"] for r in loaded)}
