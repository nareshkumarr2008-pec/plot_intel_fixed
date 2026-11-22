"""Where the map server gets its plots.

Statewide mode (data/districts/index.json exists, built by tools/build_statewide.py):
  each district is its own folder; a district is loaded the first time someone looks at it,
  and only the last MAX_DISTRICTS (default 3) stay in memory. All of Tamil Nadu, on a laptop.
Single mode (old data/parcels.parquet from add_district.py): everything loaded at start, as before.

A plot's id is district_number * 10,000,000 + its row in that district, so ids stay unique statewide.
"""
import json
import os
import re
import threading
import time
from collections import OrderedDict

import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely.geometry import box

from roads import RoadWidening

OFFSET = 10_000_000


def _norm(s):
    return re.sub(r"\s+", "", (s or "").upper())


class Store:
    """The plots of one district (or of the whole single-file dataset)."""

    def __init__(self, num, code, folder, data_dir, shared_roads=None):
        t0 = time.time()
        t = pq.read_table(os.path.join(folder, "parcels.parquet"))
        self.num, self.code = num, code
        self.rows = t.drop_columns(["geometry"]).to_pylist()
        self.geoms = shapely.make_valid(shapely.from_wkb(t.column("geometry").to_pylist()))
        self.tree = shapely.STRtree(self.geoms)
        self.by_vs = {}
        for i, r in enumerate(self.rows):
            self.by_vs.setdefault((r["lgd_village_code"], _norm(r["survey_number"])), []).append(i)
        self.rw = RoadWidening(data_dir, self.rows, self.geoms, self.tree, shared=shared_roads)
        self.bounds = [round(x, 5) for x in shapely.total_bounds(self.geoms)] if len(self.geoms) else None
        print(f"[map] loaded district {code}: {len(self.rows):,} plots in {time.time() - t0:.0f} s", flush=True)

    def gid(self, i):
        return self.num * OFFSET + int(i)


class Villages:
    """Village outlines of one district (for drawing), kept separately from the plots (they are small)."""

    def __init__(self, path):
        fc = json.load(open(path, encoding="utf-8"))["features"]
        self.features = fc
        self.bounds = np.array([shapely.geometry.shape(f["geometry"]).bounds for f in fc]) if fc else np.zeros((0, 4))

    def in_bbox(self, b):
        if not len(self.features):
            return []
        m = (self.bounds[:, 2] >= b[0]) & (self.bounds[:, 0] <= b[2]) & (self.bounds[:, 3] >= b[1]) & (self.bounds[:, 1] <= b[3])
        return [self.features[i] for i in np.nonzero(m)[0]]


class Registry:
    def __init__(self, data_dir):
        self.data = data_dir
        self.dist_dir = os.path.join(data_dir, "districts")
        self.lock = threading.Lock()
        self.loading = {}
        self.loaded = OrderedDict()                     # code -> Store (most recent last)
        self.vloaded = OrderedDict()                    # code -> Villages
        self.max_loaded = int(os.environ.get("MAX_DISTRICTS", "3"))
        self.shared_roads = None              # set by server.py: corridors computed once, reused per district
        idx = os.path.join(self.dist_dir, "index.json")
        if os.path.exists(idx):
            self.mode = "statewide"
            self.districts = json.load(open(idx, encoding="utf-8"))["districts"]
            self.num = {d["code"]: n + 1 for n, d in enumerate(self.districts)}
            self.by_code = {d["code"]: d for d in self.districts}
            self.village_index = json.load(open(os.path.join(data_dir, "villages_index.json"), encoding="utf-8"))
            self.village_district = {v["code"]: v["d"] for v in self.village_index}
            self.outlines = json.load(open(os.path.join(self.dist_dir, "outlines.geojson"), encoding="utf-8"))
            # real district outlines decide which district a point / view is in (bboxes overlap a lot)
            self.ol_codes = [f["properties"]["code"] for f in self.outlines["features"]]
            self.ol_geoms = [shapely.geometry.shape(f["geometry"]).buffer(0.01) for f in self.outlines["features"]]
            self.ol_tree = shapely.STRtree(self.ol_geoms) if self.ol_geoms else None
            self.total_parcels = sum(d["parcels"] for d in self.districts)
            bbs = [d["bbox"] for d in self.districts if d.get("bbox")]
            self.total_bounds = [min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs)]
            print(f"[map] statewide mode: {len(self.districts)} districts, {self.total_parcels:,} plots "
                  f"(loaded on demand, {self.max_loaded} kept in memory)", flush=True)
        else:
            self.mode = "single"
            print("Loading parcels…", flush=True)
            s = Store(0, "all", data_dir, data_dir)
            self.loaded["all"] = s
            self.single = s
            self.villages_all = Villages(os.path.join(data_dir, "villages.geojson"))
            self.total_parcels = len(s.rows)
            self.total_bounds = s.bounds
            self.village_index = None
            self.districts = None                       # filled by server.py from village outlines (as before)

    # ---------------- districts for a place
    def codes_for_point(self, lng, lat):
        if self.mode == "single":
            return ["all"]
        if self.ol_tree is not None:
            hits = [self.ol_codes[i] for i in self.ol_tree.query(shapely.Point(lng, lat), predicate="intersects")]
            if hits:
                return hits
            # not inside any outline (e.g. a city with no survey plots): only the nearest district within ~2 km
            near = self.ol_tree.query_nearest(shapely.Point(lng, lat), max_distance=0.02)
            return [self.ol_codes[i] for i in near[:1]]
        return [d["code"] for d in self.districts if d.get("bbox")
                and d["bbox"][0] <= lng <= d["bbox"][2] and d["bbox"][1] <= lat <= d["bbox"][3]][:1]

    def codes_for_bbox(self, b):
        if self.mode == "single":
            return ["all"]
        if self.ol_tree is not None:
            hit = {self.ol_codes[i] for i in self.ol_tree.query(box(*b), predicate="intersects")}
            out = [d for d in self.districts if d["code"] in hit]
        else:
            out = [d for d in self.districts if d.get("bbox")
                   and d["bbox"][2] >= b[0] and d["bbox"][0] <= b[2] and d["bbox"][3] >= b[1] and d["bbox"][1] <= b[3]]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2      # nearest-centre first, so the view's own district loads first
        out.sort(key=lambda d: ((d["bbox"][0] + d["bbox"][2]) / 2 - cx) ** 2 + ((d["bbox"][1] + d["bbox"][3]) / 2 - cy) ** 2)
        return [d["code"] for d in out]

    # ---------------- load on demand (one thread loads a district; others wait for it)
    def store(self, code):
        with self.lock:
            s = self.loaded.get(code)
            if s:
                self.loaded.move_to_end(code)
                return s
            ev = self.loading.get(code)
            if ev is None:
                ev = self.loading[code] = threading.Event()
                mine = True
            else:
                mine = False
        if not mine:
            ev.wait(600)
            return self.loaded.get(code)
        try:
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

    def store_for_gid(self, gid):
        gid = int(gid)
        if self.mode == "single":
            return self.single, gid
        num, i = divmod(gid, OFFSET)
        code = self.districts[num - 1]["code"]
        return self.store(code), i

    def villages(self, code):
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
            while len(self.vloaded) > 12:
                self.vloaded.popitem(last=False)
        return v

    def loaded_codes(self):
        return list(self.loaded)