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