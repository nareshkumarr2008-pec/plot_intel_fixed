"""Road-widening check, strongest evidence first.

1. Notified: the parcel's village and survey number appear in an official land-acquisition notice
   (NH Act s.3A/3D, TN Highways Act s.15), loaded from data/road_notifications.json (tools/extract_gazette.py).
2. Corridor: the parcel overlaps the standard 4-lane right-of-way around an existing national highway centre
   line (IRC: 45 m minimum, 60 m normal). This is a modelled risk screen, not an official alignment.
"""
import json
import math
import os

import shapely
from shapely import transform
from shapely.geometry import mapping, shape

from survey_numbers import norm_survey

ROW_STANDARD_M = 60.0
ROW_MIN_M = 45.0
_LAT0 = 10.4  # local equirectangular projection, good to <0.5% across one district
_KX, _KY = 111320.0 * math.cos(math.radians(_LAT0)), 110574.0
PIECE_VERTICES = 32
METHOD = (f"Modelled screen: overlap with a {ROW_STANDARD_M:.0f} m (min {ROW_MIN_M:.0f} m) 4-lane "
          "right-of-way around existing NH centre lines. Not an official alignment.")


def to_m(g):
    return transform(g, lambda c: c * [_KX, _KY])


def to_deg(g):
    return transform(g, lambda c: c / [_KX, _KY])


def _pieces(line, n: int = PIECE_VERTICES) -> list:
    """A (multi)line cut into short overlapping runs of vertices, so a nearest query measures only a few of them."""
    out = []
    for part in shapely.get_parts(line):
        xy = shapely.get_coordinates(part)
        out += [shapely.LineString(xy[k:k + n + 1]) for k in range(0, len(xy) - 1, n)]
    return out


def _rounded_geojson(g) -> dict:
    return json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 6))


class RoadWidening:
    def __init__(self, data_dir: str, rows: list[dict], geoms, tree, shared: "RoadWidening | None" = None):
        """shared: an instance whose highway lines, corridors and notices are reused instead of being rebuilt."""
        self.rows = rows
        if shared is not None:
            self.highways, self.lines_m, self.corridor_fc = shared.highways, shared.lines_m, shared.corridor_fc
            self._buffers, self._line_tree, self._piece_line = shared._buffers, shared._line_tree, shared._piece_line
            self.notices, self.notice_rows = shared.notices, shared.notice_rows
        else:
            self._build_corridors(data_dir)
            self.notices, self.notice_rows = self._load_notices(data_dir)
        self.hits = self._corridor_hits(geoms, tree)

    def _build_corridors(self, data_dir: str) -> None:
        hw_path = os.path.join(data_dir, "highways.geojson")
        if os.path.exists(hw_path):
            with open(hw_path, encoding="utf-8") as f:
                self.highways = json.load(f)["features"]
        else:
            self.highways = []
        self.lines_m = [(f["properties"]["name"], to_m(shape(f["geometry"]))) for f in self.highways]
        pieces = [(j, piece) for j, (_, line) in enumerate(self.lines_m) for piece in _pieces(line)]
        self._piece_line = [j for j, _ in pieces]
        self._line_tree = shapely.STRtree([piece for _, piece in pieces])
        self._buffers = []                     # (name, line_m, c60_m, c45_m, c60_deg)
        features = []
        for name, line in self.lines_m:
            c60, c45 = line.buffer(ROW_STANDARD_M / 2), line.buffer(ROW_MIN_M / 2)
            c60_deg = to_deg(c60)
            self._buffers.append((name, line, c60, c45, c60_deg))
            features.append({"type": "Feature", "properties": {"name": name, "row_m": ROW_STANDARD_M},
                             "geometry": _rounded_geojson(c60_deg.simplify(0.00002))})
        self.corridor_fc = {"type": "FeatureCollection", "features": features}

    def _corridor_hits(self, geoms, tree) -> dict[int, list[dict]]:
        hits: dict[int, list[dict]] = {}
        for name, line, c60, c45, c60_deg in self._buffers:
            for i in tree.query(c60_deg, predicate="intersects"):
                pm = to_m(geoms[i])
                a60 = pm.intersection(c60).area
                if a60 < 1:
                    continue
                hits.setdefault(int(i), []).append({
                    "road": name,
                    "distance_m": round(pm.distance(line), 1),
                    "area_60_m2": round(a60, 1),
                    "area_45_m2": round(pm.intersection(c45).area, 1),
                    "pct_60": round(100 * a60 / pm.area, 1) if pm.area else 0,
                })
        return hits

    @staticmethod
    def _load_notices(data_dir: str) -> tuple[dict[tuple[str, str], list[dict]], int]:
        # Notices often list sub-divisions ("88/1") while parcels are whole surveys ("88"), so each notice
        # is indexed under both numbers.
        notices: dict[tuple[str, str], list[dict]] = {}
        path = os.path.join(data_dir, "road_notifications.json")
        if not os.path.exists(path):
            return notices, 0
        with open(path, encoding="utf-8") as f:
            rows = json.load(f).get("rows", [])
        for n in rows:
            full = norm_survey(n["survey_no"])
            for k in {full, full.split("/")[0]}:
                notices.setdefault((str(n["village_lgd"]), k), []).append(n)
        return notices, len(rows)

    def _key(self, i: int) -> tuple[str, str]:
        r = self.rows[i]
        return r["lgd_village_code"], norm_survey(r["survey_number"])

    def flag(self, i: int) -> int:
        """0 = none, 1 = in a modelled corridor, 2 = officially notified."""
        if self._key(i) in self.notices:
            return 2
        return 1 if i in self.hits else 0

    def nearest(self, geom_deg) -> dict | None:
        if not self.lines_m:
            return None
        idx, dist = self._line_tree.query_nearest(to_m(geom_deg), return_distance=True)
        j = min(self._piece_line[k] for k in idx)
        return {"road": self.lines_m[j][0], "distance_m": round(float(dist[0]))}

    def check(self, i: int, geom_deg) -> dict:
        notices = self.notices.get(self._key(i), [])
        hits = self.hits.get(i, [])
        status = "notified" if notices else "corridor" if hits else "clear"
        return {
            "status": status,
            "notices": notices,
            "corridor": hits,
            "nearest_nh": None if hits else self.nearest(geom_deg),
            "method": METHOD,
            "sources_checked": ["NH centre lines (MoRTH via datta07/INDIAN-SHAPEFILES)",
                                f"Gazette acquisition notices loaded: {self.notice_rows} rows"],
        }

    def stats(self) -> dict:
        return {"highways": [n for n, _ in self.lines_m], "parcels_in_corridor": len(self.hits),
                "notified_rows": self.notice_rows}
