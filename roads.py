"""Road-widening check for the demo.

Two layers of evidence, strongest first:

1. NOTIFIED  – the parcel's village + survey number appears in an official land-acquisition
               notice (NH Act s.3A/3D, TN Highways Act s.15). Loaded from
               data/road_notifications.json (fill it with tools/extract_gazette.py).
2. CORRIDOR  – modelled: the parcel overlaps the standard 4-lane right-of-way around an
               existing national highway centre line (IRC guidance: 45 m minimum, 60 m normal,
               i.e. 22.5 m / 30 m each side of the centre line). This is a risk screen, NOT an
               official alignment. Replace with TNGIS / NHAI alignment layers once approved.
"""
import json, math, os, re
import shapely
from shapely import transform
from shapely.geometry import shape, mapping

ROW_STANDARD_M = 60.0
ROW_MIN_M = 45.0
_LAT0 = 10.4  # local equirectangular projection, good to <0.5% across one district
_KX, _KY = 111320.0 * math.cos(math.radians(_LAT0)), 110574.0


def to_m(g):
    return transform(g, lambda c: c * [_KX, _KY])


def to_deg(g):
    return transform(g, lambda c: c / [_KX, _KY])


def _norm(s):
    return re.sub(r"\s+", "", str(s or "")).upper()


class RoadWidening:
    def __init__(self, data_dir, rows, geoms, tree, shared=None):
        """shared: another RoadWidening whose highway lines and corridor shapes are reused
        (statewide mode builds them once, not again for every district)."""
        self.rows = rows
        if shared is not None:
            self.highways, self.lines_m, self.corridor_fc = shared.highways, shared.lines_m, shared.corridor_fc
            self._buffers = shared._buffers
        else:
            hw_path = os.path.join(data_dir, "highways.geojson")
            self.highways = json.load(open(hw_path, encoding="utf-8"))["features"] if os.path.exists(hw_path) else []
            self.lines_m = [(f["properties"]["name"], to_m(shape(f["geometry"]))) for f in self.highways]
            self.corridor_fc = {"type": "FeatureCollection", "features": []}
            self._buffers = []                     # (name, line_m, c60_m, c45_m, c60_deg)
            for name, line in self.lines_m:
                c60, c45 = line.buffer(ROW_STANDARD_M / 2), line.buffer(ROW_MIN_M / 2)
                c60_deg = to_deg(c60)
                self._buffers.append((name, line, c60, c45, c60_deg))
                self.corridor_fc["features"].append({"type": "Feature",
                    "properties": {"name": name, "row_m": ROW_STANDARD_M},
                    "geometry": json.loads(json.dumps(mapping(c60_deg.simplify(0.00002))),
                                           parse_float=lambda x: round(float(x), 6))})

        # modelled corridors: which plots of THIS set touch them
        self.hits = {}  # parcel index -> list of corridor hits
        for name, line, c60, c45, c60_deg in self._buffers:
            for i in tree.query(c60_deg, predicate="intersects"):
                pm = to_m(geoms[i])
                a60 = pm.intersection(c60).area
                if a60 < 1:
                    continue
                self.hits.setdefault(int(i), []).append({
                    "road": name,
                    "distance_m": round(pm.distance(line), 1),
                    "area_60_m2": round(a60, 1),
                    "area_45_m2": round(pm.intersection(c45).area, 1),
                    "pct_60": round(100 * a60 / pm.area, 1) if pm.area else 0,
                })

        # official notifications (village LGD + survey number).
        # Notices often list sub-divisions ("88/1") while the map's parcels are whole surveys ("88"),
        # so each notice is indexed under both; a parcel then matches its own number.
        self.notices, self.notice_rows = {}, 0
        np_ = os.path.join(data_dir, "road_notifications.json")
        if os.path.exists(np_):
            for n in json.load(open(np_, encoding="utf-8")).get("rows", []):
                self.notice_rows += 1
                full = _norm(n["survey_no"])
                base = full.split("/")[0]
                for k in {full, base}:
                    self.notices.setdefault((str(n["village_lgd"]), k), []).append(n)

    def flag(self, i):
        """0 = none, 1 = in modelled corridor, 2 = officially notified."""
        r = self.rows[i]
        if (r["lgd_village_code"], _norm(r["survey_number"])) in self.notices:
            return 2
        return 1 if i in self.hits else 0

    def check(self, i, geom_deg):
        r = self.rows[i]
        notices = self.notices.get((r["lgd_village_code"], _norm(r["survey_number"])), [])
        hits = self.hits.get(i, [])
        nearest = None
        if not hits and self.lines_m:
            pm = to_m(geom_deg)
            name, d = min(((n, pm.distance(l)) for n, l in self.lines_m), key=lambda x: x[1])
            nearest = {"road": name, "distance_m": round(d)}
        if notices:
            status = "notified"
        elif hits:
            status = "corridor"
        else:
            status = "clear"
        return {
            "status": status,
            "notices": notices,
            "corridor": hits,
            "nearest_nh": nearest,
            "method": (f"Modelled screen: overlap with a {ROW_STANDARD_M:.0f} m (min {ROW_MIN_M:.0f} m) 4-lane "
                       "right-of-way around existing NH centre lines. Not an official alignment."),
            "sources_checked": ["NH centre lines (MoRTH via datta07/INDIAN-SHAPEFILES)",
                                f"Gazette acquisition notices loaded: {self.notice_rows} rows"],
        }

    def stats(self):
        return {"highways": [n for n, _ in self.lines_m], "parcels_in_corridor": len(self.hits),
                "notified_rows": self.notice_rows}