"""Water bodies and groundwater for a plot – computed on the map server, like road widening.

Data files (optional – each check says "not loaded" when its file is missing):
  data/water_bodies.geojson  polygons (lakes, tanks/eri, ponds/kulam, reservoirs) and lines
                             (rivers, canals, channels). Built by tools/build_water.py from
                             OpenStreetMap, or from the TNGIS water bodies layer if you get it.
  data/groundwater.json      CGWB / India-WRIS observation wells with depth to water.
                             Built by tools/build_groundwater.py from the CGWB CSV or PDF.
"""
import json, math, os

import numpy as np
import shapely
from shapely.geometry import shape

NEAR_M = 50          # "next to a water body" – the usual buffer for tanks / channels
LOOK_M = 500         # report the nearest water body within this distance
WELL_KM = 15         # nearest wells within this radius


def _m_per_deg(lat):
    return 111320.0, 111320.0 * math.cos(math.radians(lat))


def _deg(m, lat):
    """metres -> degrees (average of lat/lon scale; good enough for 50–500 m buffers)."""
    a, b = _m_per_deg(lat)
    return m / ((a + b) / 2)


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


class Groundwater:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "groundwater.json")
        self.wells, self.source = [], ""
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.wells = d.get("wells", [])
            self.source = d.get("source", "CGWB observation wells")
        self.lat = np.array([w["lat"] for w in self.wells]) if self.wells else None
        self.lon = np.array([w["lon"] for w in self.wells]) if self.wells else None

    def stats(self):
        return f"{len(self.wells):,} wells" if self.wells else "not loaded (run tools/build_groundwater.py)"

    def check(self, lat, lon):
        if not self.wells:
            return {"status": "not_loaded", "note": "Groundwater data is not loaded on this server (tools/build_groundwater.py)."}
        r = 6371.0
        p1, p2 = np.radians(lat), np.radians(self.lat)
        dl = np.radians(self.lon - lon)
        km = 2 * r * np.arcsin(np.sqrt(np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2))
        idx = [int(i) for i in np.argsort(km)[:3] if km[i] <= WELL_KM]
        if not idx:
            return {"status": "none_near", "note": f"No observation well within {WELL_KM} km.", "source": self.source}
        wells = []
        for i in idx:
            w = self.wells[i]
            wells.append({"name": w.get("name", ""), "type": w.get("type", ""), "distance_km": round(float(km[i]), 1),
                          "depth_m": w.get("depth_m"), "date": w.get("date", ""),
                          "change_m": w.get("change_m"), "change_note": w.get("change_note", "")})
        depths = [w["depth_m"] for w in wells if isinstance(w["depth_m"], (int, float))]
        avg = round(sum(depths) / len(depths), 1) if depths else None
        band = None if avg is None else "shallow" if avg < 5 else "moderate" if avg < 15 else "deep" if avg < 30 else "very deep"
        return {"status": "ok", "wells": wells, "avg_depth_m": avg, "band": band, "source": self.source}


def _load_fc(path):
    if not os.path.exists(path):
        return [], [], None, ""
    with open(path, encoding="utf-8") as f:
        fc = json.load(f)
    geoms, props = [], []
    for ft in fc.get("features", []):
        try:
            g = shapely.make_valid(shape(ft["geometry"]))
        except Exception:
            continue
        if not g.is_empty:
            geoms.append(g)
            props.append(ft.get("properties") or {})
    return geoms, props, (shapely.STRtree(geoms) if geoms else None), fc.get("source", "")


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


def _corridor_m(kind, kv):
    """Half-width of the usual right-of-way of an overhead line, by voltage (approximate, metres)."""
    if kind == "minor line":
        return 7.5                      # 11–33 kV distribution
    if kv >= 400:
        return 26.0
    if kv >= 220:
        return 17.5
    if kv >= 110:
        return 13.5
    if kv >= 66:
        return 9.0
    if kv > 0:
        return 7.5
    return 13.5                         # transmission line with no voltage tag: assume 110 kV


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

<<<<<<< HEAD

class Nearby:
    """Nearest school / hospital / transport / IT park etc. from data/amenities.geojson (OpenStreetMap).
    Straight-line distances ("as the crow flies"), not road distances."""
    # category: (label, search radius km, how many to list)
    CATS = {
        "school": ("School", 5, 5), "college": ("College / university", 15, 5), "hospital": ("Hospital", 15, 5),
        "clinic": ("Clinic", 5, 5), "bus_stand": ("Bus stand", 15, 3), "railway": ("Railway station", 30, 3),
        "metro": ("Metro station", 15, 3), "airport": ("Airport", 150, 2), "junction": ("NH intersection", 40, 2),
        "it_park": ("IT park", 40, 3), "rail_line": ("Railway line", 5, 1), "metro_line": ("Metro line", 5, 1),
        "industrial": ("Industrial area", 2, 3), "landfill": ("Landfill / dump yard", 3, 2),
    }
    WARN_M = {"landfill": 1000, "industrial": 500}         # nuisance warnings within these distances

    def __init__(self, data_dir):
        geoms, props, _tree, self.source = _load_fc(os.path.join(data_dir, "amenities.geojson"))
        self.by = {}
        for g, p in zip(geoms, props):
            self.by.setdefault(p.get("cat"), ([], []))
            self.by[p.get("cat")][0].append(g)
            self.by[p.get("cat")][1].append(p)
        self.trees = {c: shapely.STRtree(gs) for c, (gs, _) in self.by.items() if gs}

    def stats(self):
        if not self.trees:
            return "not loaded (run tools/build_osm_layers.py nearby)"
        return ", ".join(f"{c} {len(self.by[c][0])}" for c in sorted(self.by))

    def check(self, g):
        if not self.trees:
            return {"status": "not_loaded", "note": "Nearby places are not loaded on this server (tools/build_osm_layers.py nearby)."}
        lat = g.centroid.y
        one_m = _deg(1, lat)
        out, warnings = {}, []
        for cat, (label, km, n) in self.CATS.items():
            tree = self.trees.get(cat)
            if tree is None:
                continue
            gs, ps = self.by[cat]
            hits = []
            for j in tree.query(g.buffer(km * 1000 * one_m)):
                d = g.distance(gs[j]) / one_m
                if d <= km * 1000:                       # the index returns a square; keep only the real radius
                    hits.append((d, j))
            hits.sort()
            items = [{"name": ps[j].get("name") or "", "km": round(d / 1000, 2), "inside": d < 1} for d, j in hits[:n]]
            if items:
                out[cat] = {"label": label, "items": items}
            if cat in self.WARN_M and hits and hits[0][0] <= self.WARN_M[cat]:
                d, j = hits[0]
                warnings.append({"cat": cat, "label": label, "name": ps[j].get("name") or "", "m": round(d),
                                 "inside": d < 1})
        return {"status": "ok", "places": out, "warnings": warnings, "source": self.source,
                "note": "Straight-line distance; OpenStreetMap can miss small or new places."}
=======
def _m_per_deg_geodetic(lat):
    """Metres per degree of latitude and of longitude on the WGS84 ellipsoid (the standard series, good to centimetres)."""
    p = math.radians(lat)
    north = 111132.92 - 559.82 * math.cos(2 * p) + 1.175 * math.cos(4 * p) - 0.0023 * math.cos(6 * p)
    east = 111412.84 * math.cos(p) - 93.5 * math.cos(3 * p) + 0.118 * math.cos(5 * p)
    return north, east


COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")

# Plain-language meaning of the location warnings tools/build_tasmac.py can attach to a shop
TASMAC_WHY = {
    "far_from_its_taluk": "it is mapped far from the taluk TASMAC lists it in",
    "outside_its_taluk": "it is mapped outside the taluk TASMAC lists it in",
    "coarse_precision": "its published position is rounded coarsely",
    "mirror_fix_only": "its position comes only from a secondary copy of the TASMAC data",
    "mirror_differs": "TASMAC's list and the secondary copy give different positions",
    "not_in_district_list": "it is missing from TASMAC's own district list",
    "no_fix": "no position is published for it",
    "taluk_label_differs": "the taluk name differs from the map, though the address matches the position",
}


class TasmacShops:
    """TASMAC retail shops from data/tasmac_shops.json (built by tools/build_tasmac.py): how far a plot is from them.

    The distance runs from the plot boundary (not its centre) to the shop's mapped point, measured in a local metric projection, so it is a straight line and not a road distance. Only shops flagged 'trading' count as operating; closed, not trading and unknown shops are reported separately. Shop positions are as published by TASMAC, not surveyed.

    The trading flag comes from the TASMAC Ledger (see tools/build_tasmac.py). A list built with --no-mirror has no such flag, and then every shop that is not marked closed counts as operating, so a plot is never told that nothing is near.
    """
    RADII_M = (500, 1000, 2000, 5000)   # counts of operating shops within these distances
    LIST_N = 5                          # operating shops listed, nearest first
    LOOK_M = 50000                      # nothing farther than this is reported
    UNCERTAIN_M = 2000                  # a shop with a location warning inside this distance is flagged as uncertain
    ROUND_M = 10                        # distances are rounded to this many metres: the positions are not that exact
    MAP_LIMIT = 3000                    # most shops sent for the map layer in one request
    status_known = True                 # False for a list built without the TASMAC Ledger: it has no trading flags

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "tasmac_shops.json")
        self.shops, self.meta, self.unlocated = [], {}, {}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.meta = d.get("meta", {})
            self.status_known = bool(self.meta.get("sources", {}).get("mirror"))
            for s in d.get("shops", []):
                if s.get("lat") is not None and s.get("lon") is not None:
                    self.shops.append(s)
                elif self._is_operating(s):
                    self.unlocated[s.get("district", "")] = self.unlocated.get(s.get("district", ""), 0) + 1
        self.lat = np.array([s["lat"] for s in self.shops], dtype=float)
        self.lon = np.array([s["lon"] for s in self.shops], dtype=float)
        self.operating = np.array([self._is_operating(s) for s in self.shops], dtype=bool)

    def _is_operating(self, s):
        return s.get("status") == "trading" if self.status_known else s.get("status") not in ("closed", "not_trading")

    @property
    def source(self):
        src = self.meta.get("sources", {})
        text = "TASMAC consumer portal shop locator (tasmac.tn.gov.in), fetched " + (src.get("official_fetched_at") or "")[:10]
        return text + (", trading status from TASMAC Ledger (Reclaim Chennai)" if src.get("mirror") else "")

    def stats(self):
        if not self.shops:
            return "not loaded (run tools/build_tasmac.py)"
        return f"{len(self.shops):,} shops ({int(self.operating.sum()):,} trading)" if self.status_known else \
            f"{len(self.shops):,} shops (trading status not available: all not marked closed count as operating)"

    def _round(self, m):
        return int(round(m / self.ROUND_M) * self.ROUND_M)

    def _item(self, i, dist_m, x, y):
        s = self.shops[i]
        on_plot = dist_m < 1
        bearing = (math.degrees(math.atan2(x, y)) + 360) % 360
        return {"no": s["no"], "distance_m": self._round(dist_m), "on_plot": on_plot,
                "direction": "" if on_plot else COMPASS[int(((bearing + 22.5) % 360) // 45)],
                "address": s["address"], "taluk": s["taluk"], "district": s["district"], "status": s["status"],
                "conf": s["conf"], "mall": s["mall"], "lat": s["lat"], "lon": s["lon"],
                # warnings are only worth showing when the position itself is in doubt
                "warn": [TASMAC_WHY.get(w, w) for w in s["why"]] if s["conf"] != "ok" else []}

    @staticmethod
    def _link(poly, x, y, lat0, lon0, kx, ky):
        """Line from the closest point of the plot boundary to a shop, as [lon, lat] pairs, for drawing on the map."""
        line = shapely.shortest_line(poly, shapely.Point(x, y))
        (ax, ay), (bx, by) = line.coords[0], line.coords[-1]
        return [[round(lon0 + ax / kx, 6), round(lat0 + ay / ky, 6)], [round(lon0 + bx / kx, 6), round(lat0 + by / ky, 6)]]

    def check(self, g, district=""):
        if not self.shops:
            return {"status": "not_loaded", "note": "TASMAC shop data is not loaded on this server (tools/build_tasmac.py)."}
        c = g.centroid
        lat0, lon0 = c.y, c.x
        ky, kx = _m_per_deg_geodetic(lat0)
        x, y = (self.lon - lon0) * kx, (self.lat - lat0) * ky
        cand = np.flatnonzero(np.hypot(x, y) <= self.LOOK_M + 5000)     # a survey plot is never wider than a few km
        poly = shapely.transform(g, lambda a: np.column_stack([(a[:, 0] - lon0) * kx, (a[:, 1] - lat0) * ky]))
        d = shapely.distance(poly, shapely.points(x[cand], y[cand])) if cand.size else np.array([])
        keep = d <= self.LOOK_M
        cand, d = cand[keep], d[keep]
        order = np.argsort(d)
        op, other, nearest_i = [], [], None
        for k in order:
            i = int(cand[k])
            item = self._item(i, float(d[k]), float(x[i]), float(y[i]))
            if self.operating[i]:
                nearest_i = i if nearest_i is None else nearest_i
                op.append(item)
            else:
                other.append(item)
        if op and not op[0]["on_plot"]:
            op[0]["link"] = self._link(poly, float(x[nearest_i]), float(y[nearest_i]), lat0, lon0, kx, ky)
        d_op = d[self.operating[cand]]
        within = {str(r): int((d_op <= r).sum()) for r in self.RADII_M}
        uncertain = sum(1 for it in op if it["distance_m"] <= self.UNCERTAIN_M and it["conf"] != "ok")
        return {
            "status": "ok" if op else "none_near",
            "nearest": op[0] if op else None,
            "nearby": op[:self.LIST_N],
            "within": within,
            "uncertain": uncertain, "uncertain_m": self.UNCERTAIN_M,
            "other": {"within_1000": sum(1 for it in other if it["distance_m"] <= 1000), "nearest": other[0] if other else None},
            "unlocated_trading_in_district": self.unlocated.get(district, 0),
            "look_m": self.LOOK_M, "round_m": self.ROUND_M, "source": self.source, "built_at": self.meta.get("built_at", ""),
            "note": ("Straight-line distance from the plot boundary to the shop's mapped point, rounded to "
                     f"{self.ROUND_M} m. The positions are as published by TASMAC and are not surveyed; the road distance is longer."
                     + ("" if self.status_known else " Trading status was not available when this list was built, so every shop "
                        "not marked closed is counted as operating.")),
        }

    def in_bbox(self, bbox):
        """Shops inside west,south,east,north as GeoJSON points for the map layer."""
        w, s, e, n = bbox
        idx = np.flatnonzero((self.lon >= w) & (self.lon <= e) & (self.lat >= s) & (self.lat <= n))
        feats = [{"type": "Feature", "properties": {"no": self.shops[i]["no"],
                                                    "status": "trading" if self.operating[i] else self.shops[i]["status"],
                                                    "conf": self.shops[i]["conf"], "taluk": self.shops[i]["taluk"]},
                  "geometry": {"type": "Point", "coordinates": [self.shops[i]["lon"], self.shops[i]["lat"]]}}
                 for i in idx[:self.MAP_LIMIT]]
        return {"type": "FeatureCollection", "features": feats, "truncated": len(idx) > self.MAP_LIMIT}
>>>>>>> f0c3deb719364452b4295dc2df01226e6fd09b10
