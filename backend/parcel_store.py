"""Survey plots for the map server.

Statewide mode (data/districts/index.json, built by tools/build_statewide.py) loads each district the first
time it is viewed and keeps only the MAX_DISTRICTS most recently used in memory. Single mode
(data/parcels.parquet from tools/add_district.py) loads everything at start.

A plot id is district_number * OFFSET + its row in that district, so ids are unique statewide.
"""
import json
import os
import threading
import time
from collections import OrderedDict

import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely.geometry import box, shape

from roads import RoadWidening
from survey_numbers import norm_survey, survey_lineage  # noqa: F401  (survey_lineage is part of this module's API)

OFFSET = 10_000_000
DEFAULT_MAX_DISTRICTS = 3
MAX_VILLAGE_SETS = 12
LOAD_WAIT_S = 600


def _survey_keys(row: dict) -> tuple[str, ...]:
    survey, sub = norm_survey(row["survey_number"]), norm_survey(row.get("sub_division"))
    return (survey, f"{survey}/{sub}") if sub else (survey,)


def _max_districts() -> int:
    return max(1, int(os.environ.get("MAX_DISTRICTS", DEFAULT_MAX_DISTRICTS)))


def _read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Store:
    """The plots of one district, or of the whole single-file dataset."""

    def __init__(self, num: int, code: str, folder: str, data_dir: str, shared_roads: RoadWidening | None = None):
        t0 = time.time()
        t = pq.read_table(os.path.join(folder, "parcels.parquet"))
        self.num, self.code = num, code
        self.rows = t.drop_columns(["geometry"]).to_pylist()
        self.geoms = shapely.make_valid(shapely.from_wkb(t.column("geometry").to_pylist()))
        self.tree = shapely.STRtree(self.geoms)
        self.by_vs: dict[tuple[str, str], list[int]] = {}
        for i, r in enumerate(self.rows):
            for key in _survey_keys(r):
                self.by_vs.setdefault((r["lgd_village_code"], key), []).append(i)
        self.rw = RoadWidening(data_dir, self.rows, self.geoms, self.tree, shared=shared_roads)
        self.bounds = [round(x, 5) for x in shapely.total_bounds(self.geoms)] if len(self.geoms) else None
        print(f"[map] loaded district {code}: {len(self.rows):,} plots in {time.time() - t0:.0f} s", flush=True)

    def gid(self, i: int) -> int:
        return self.num * OFFSET + int(i)


class Villages:
    """Village outlines of one district, for drawing."""

    def __init__(self, path: str):
        self.features = _read_json(path)["features"]
        self.bounds = (np.array([shape(f["geometry"]).bounds for f in self.features]) if self.features
                       else np.zeros((0, 4)))

    def in_bbox(self, b: list[float]) -> list[dict]:
        bb = self.bounds
        m = (bb[:, 2] >= b[0]) & (bb[:, 0] <= b[2]) & (bb[:, 3] >= b[1]) & (bb[:, 1] <= b[3])
        return [self.features[i] for i in np.flatnonzero(m)]


class Registry:
    def __init__(self, data_dir: str):
        self.data = data_dir
        self.dist_dir = os.path.join(data_dir, "districts")
        self.lock = threading.Lock()
        # One district loads at a time, so peak memory stays at max_loaded + 1 districts.
        self.load_slot = threading.Lock()
        self.loading: dict[str, threading.Event] = {}
        self.loaded: OrderedDict[str, Store] = OrderedDict()
        self.vloaded: OrderedDict[str, Villages] = OrderedDict()
        self.max_loaded = _max_districts()
        self.shared_roads: RoadWidening | None = None
        if os.path.exists(os.path.join(self.dist_dir, "index.json")):
            self._init_statewide()
        else:
            self._init_single()

    def _init_statewide(self) -> None:
        self.mode = "statewide"
        self.districts = _read_json(os.path.join(self.dist_dir, "index.json"))["districts"]
        self.num = {d["code"]: n + 1 for n, d in enumerate(self.districts)}
        self.village_index = _read_json(os.path.join(self.data, "villages_index.json"))
        self.village_district = {v["code"]: v["d"] for v in self.village_index}
        self.outlines = _read_json(os.path.join(self.dist_dir, "outlines.geojson"))
        # District bboxes overlap heavily, so the outlines decide which district a point or view is in.
        self.ol_codes = [f["properties"]["code"] for f in self.outlines["features"]]
        ol_geoms = [shape(f["geometry"]).buffer(0.01) for f in self.outlines["features"]]
        self.ol_tree = shapely.STRtree(ol_geoms) if ol_geoms else None
        self.total_parcels = sum(d["parcels"] for d in self.districts)
        bbs = [d["bbox"] for d in self.districts if d.get("bbox")]
        self.total_bounds = [min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs)]
        print(f"[map] statewide mode: {len(self.districts)} districts, {self.total_parcels:,} plots "
              f"(loaded on demand, {self.max_loaded} kept in memory)", flush=True)

    def _init_single(self) -> None:
        self.mode = "single"
        print("Loading parcels…", flush=True)
        self.single = Store(0, "all", self.data, self.data)
        self.loaded["all"] = self.single
        self.villages_all = Villages(os.path.join(self.data, "villages.geojson"))
        self.total_parcels = len(self.single.rows)
        self.total_bounds = self.single.bounds
        self.village_index = None
        self.districts = None

    def codes_for_point(self, lng: float, lat: float) -> list[str]:
        if self.mode == "single":
            return ["all"]
        pt = shapely.Point(lng, lat)
        if self.ol_tree is not None:
            hits = [self.ol_codes[i] for i in self.ol_tree.query(pt, predicate="intersects")]
            if hits:
                return hits
            # Outside every outline (a city area with no survey plots): only the nearest district within about 2 km.
            return [self.ol_codes[i] for i in self.ol_tree.query_nearest(pt, max_distance=0.02)[:1]]
        return [d["code"] for d in self.districts if d.get("bbox")
                and d["bbox"][0] <= lng <= d["bbox"][2] and d["bbox"][1] <= lat <= d["bbox"][3]][:1]

    def codes_for_bbox(self, b: list[float]) -> list[str]:
        """Districts in the view, nearest centre first so the view's own district loads first."""
        if self.mode == "single":
            return ["all"]
        if self.ol_tree is not None:
            hit = {self.ol_codes[i] for i in self.ol_tree.query(box(*b), predicate="intersects")}
            out = [d for d in self.districts if d["code"] in hit]
        else:
            out = [d for d in self.districts if d.get("bbox")
                   and d["bbox"][2] >= b[0] and d["bbox"][0] <= b[2] and d["bbox"][3] >= b[1] and d["bbox"][1] <= b[3]]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        out.sort(key=lambda d: ((d["bbox"][0] + d["bbox"][2]) / 2 - cx) ** 2 + ((d["bbox"][1] + d["bbox"][3]) / 2 - cy) ** 2)
        return [d["code"] for d in out]

    def store(self, code: str) -> Store | None:
        """The district's plots, loading them if needed; concurrent callers wait for a single load."""
        with self.lock:
            s = self.loaded.get(code)
            if s:
                self.loaded.move_to_end(code)
                return s
            ev = self.loading.get(code)
            mine = ev is None
            if mine:
                ev = self.loading[code] = threading.Event()
        if not mine:
            ev.wait(LOAD_WAIT_S)
            return self.loaded.get(code)
        try:
            with self.load_slot:
                s = Store(self.num[code], code, os.path.join(self.dist_dir, code), self.data, self.shared_roads)
                with self.lock:
                    self.loaded[code] = s
                    while len(self.loaded) > self.max_loaded:
                        old, _ = self.loaded.popitem(last=False)
                        print(f"[map] unloaded district {old} (keeping {self.max_loaded} in memory)", flush=True)
            return s
        finally:
            with self.lock:
                self.loading.pop(code, None)
            ev.set()

    def villages(self, code: str) -> Villages:
        if self.mode == "single":
            return self.villages_all
        with self.lock:
            v = self.vloaded.get(code)
            if v:
                self.vloaded.move_to_end(code)
                return v
        v = Villages(os.path.join(self.dist_dir, code, "villages.geojson"))
        with self.lock:
            self.vloaded[code] = v
            while len(self.vloaded) > MAX_VILLAGE_SETS:
                self.vloaded.popitem(last=False)
        return v

    def loaded_codes(self) -> list[str]:
        return list(self.loaded)
