"""PlotChoice map API on http://localhost:8000; also serves ../frontend/dist when it has been built.

In development run the React app with `npm run dev` in ../frontend (Vite proxies /api here).

  GET /api/meta                         source, districts, bbox
  GET /api/parcels?bbox=w,s,e,n         survey polygons in view (GeoJSON, capped)
  GET /api/parcel?lng=..&lat=..         the parcel containing a point
  GET /api/find?village=CODE&survey=NO  a survey number in a village, else its nearest parent survey
  GET /api/villages?q=text              village search by name, taluk or LGD code
  GET /api/villagegeo?bbox=..&z=..      village outlines (district outlines when zoomed out)
  GET /api/tasmac?bbox=..               TASMAC shop points in view
  GET /api/roads                        NH centre lines and modelled widening corridors
  GET|POST /api/docs/...                forwarded to the document fetcher (fetcher_bridge.py)

Only ../frontend/dist is served as static content, never this folder's data or settings.
"""
import gzip
import heapq
import json
import math
import os
import re
import select
import socket
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from json.encoder import encode_basestring as _js_str
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# numpy's OpenBLAS reserves buffers for every CPU thread when imported (369 MB on a 12-core PC, 15 MB with one).
# This server does no matrix maths, so one thread is enough. Must be set before numpy is first imported.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import shapely
from shapely.geometry import Point, box

import adjoining
import plot_shape
import fetcher_bridge
import railway_db
from approvals import Approvals
import bus_db
from environment import (HeritageZones, BurialGrounds, FloodHazard, Groundwater, LocalBodies, MappedZones, Nearby, PowerLines, SoilType,
                         TasmacShops, TngisZones, merge_water,
                         WaterBodies)
from parcel_store import Registry, Store
from roads import RoadWidening
from acquisition import AcquisitionNotices
from survey_numbers import survey_lineage

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DIST = os.path.join(os.path.dirname(HERE), "frontend", "dist")
CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "")                     # only when the frontend is on another origin
SOURCE = "TNGIS cadastral snapshot (via DataMeet / ramSeraph indian_cadastrals) — demo only"
PARCEL_LIMIT = 9000
OUTLINE_DISTRICTS = 6
OUTLINE_FEATURES = 4000
VILLAGE_RESULTS = 40
NEIGHBOUR_LIMIT = 20
SHAPE_NEAR_DEG = 0.00002   # ~2 m: surveys this close count when finding the open (road) sides of a plot
POST_LIMIT = 64_000
UPLOAD_LIMIT = 22_000_000                                           # a 15 MB file as base64
WORKERS = max(4, int(os.environ.get("HTTP_WORKERS", "32")))          # request threads (document calls can wait 150 s)
# Work that is wasted if the browser has already moved on (the map cancels a view's request when it pans again).
SKIP_IF_GONE = {"/api/parcels", "/api/villagegeo", "/api/parcel", "/api/find", "/api/tasmac"}
ZONE_CHECKS = ("railway", "aerodrome", "quarry", "defence")
TNGIS_ZONE_CHECKS = tuple(TngisZones.CHECKS)
HERITAGE_CHECKS = tuple(HeritageZones.CHECKS)
DOCS_PATH = re.compile(rf"^/api/docs/({'|'.join(map(re.escape, fetcher_bridge.PREFIX))})/(.+)$")


def load_json(name: str):
    # names.json written by older Windows builds is in cp1252, not UTF-8.
    with open(os.path.join(DATA, name), "rb") as f:
        raw = f.read()
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


REG = Registry(DATA)
NAMES = load_json("names.json")

if REG.mode == "single":
    VILLAGE_PROPS = [f["properties"] for f in REG.villages_all.features]
    VILLAGE_TALUK = {}
    for _r in REG.single.rows:
        VILLAGE_TALUK.setdefault(_r["lgd_village_code"], NAMES["taluk"].get(_r["lgd_taluk_code"], ""))
else:
    VILLAGE_PROPS = REG.village_index
    VILLAGE_TALUK = {v["code"]: v.get("t", "") for v in VILLAGE_PROPS}
VILLAGE_DISTRICT = {p["code"]: NAMES["district"].get(p.get("d"), "") for p in VILLAGE_PROPS}
# Lower-cased search keys, built once instead of on every keystroke.
VILLAGE_KEYS = [(p["name"].lower(), p["code"].lower(), VILLAGE_TALUK.get(p["code"], "").lower(), p)
                for p in VILLAGE_PROPS]


def _district_extents() -> list[dict]:
    """Single mode: a bbox per district from its village centres, ignoring stray mis-coded villages far away."""
    groups: dict[str, list[tuple[float, float]]] = {}
    for p in VILLAGE_PROPS:
        if p.get("n", 0) >= 10 and p.get("d"):
            groups.setdefault(p["d"], []).append((p["lng"], p["lat"]))
    out = []
    for code, vs in groups.items():
        mx, my = float(np.median([v[0] for v in vs])), float(np.median([v[1] for v in vs]))
        near = [v for v in vs if abs(v[0] - mx) < 0.8 and abs(v[1] - my) < 0.8]
        pad = 0.03
        b = [min(x[0] for x in near) - pad, min(x[1] for x in near) - pad,
             max(x[0] for x in near) + pad, max(x[1] for x in near) + pad]
        out.append({"code": code, "name": NAMES["district"].get(code, code),
                    "bbox": [round(x, 4) for x in b], "villages": len(vs)})
    return sorted(out, key=lambda d: d["name"])


DISTRICTS = REG.districts if REG.mode == "statewide" else _district_extents()
print(f"{REG.total_parcels:,} parcels, {len(VILLAGE_PROPS):,} villages ({REG.mode} mode)")
ROADS = RoadWidening(DATA, [], [], shapely.STRtree([]))
REG.shared_roads = ROADS
print(f"Road widening: {len(ROADS.lines_m)} national highways")
WATER = WaterBodies(DATA)
TNGIS_WATER = WaterBodies(DATA, "tngis_water.geojson", "TNGIS water bodies", "tools/build_tngis_layers.py")
GW = Groundwater(DATA)
BURIAL = BurialGrounds(DATA)
POWER = PowerLines(DATA)
NEARBY = Nearby(DATA)
TASMAC = TasmacShops(DATA)
ZONES = MappedZones(DATA)
TNGIS_ZONES = TngisZones(DATA)
LOCAL_BODIES = LocalBodies(DATA)
HERITAGE = HeritageZones(DATA)
APPROVALS = Approvals()
ACQUISITION = AcquisitionNotices(DATA)
FLOOD = FloodHazard(DATA)
SOIL = SoilType(DATA)
print(f"Nearby places: {NEARBY.stats()}")
print(f"Water bodies: {WATER.stats()} · Groundwater: {GW.stats()} · Burial grounds: {BURIAL.stats()} · Power: {POWER.stats()}")
print(f"TASMAC shops: {TASMAC.stats()}")
print(f"Land acquisition notices: {ACQUISITION.stats()}")
print(f"OSM zones: {ZONES.stats()} · Flood hazard: {FLOOD.stats()} · Soil: {SOIL.stats()}")
print(f"TNGIS zones: {TNGIS_ZONES.stats()} · TNGIS water: {TNGIS_WATER.stats()} · Local bodies: {LOCAL_BODIES.stats()}")
print(f"Approvals: {APPROVALS.stats()} · ASI monuments and Ramsar wetlands: {HERITAGE.stats()}")


def area_m2(g) -> float:
    return g.area * (111320.0 ** 2) * math.cos(math.radians(g.centroid.y))


_SPLIT = 134217729.0                                                # 2**27 + 1, for Dekker's exact product
_E6_HI = _SPLIT * 1e6 - (_SPLIT * 1e6 - 1e6)
_E6_LO = 1e6 - _E6_HI


def _round6(coords):
    """Round to 6 decimals exactly as Python's round() does, for a whole coordinate array at once.

    np.round(x, 6) multiplies by 1e6 first, and that product is itself rounded, so a value at a tie such as
    78.7451085 (10% of the cadastral coordinates, which have 7 decimals) can go the wrong way. Here the exact
    error of the product is computed too (Dekker), which tells which side of the tie the true value is on.
    """
    p = coords * 1e6
    t = _SPLIT * coords
    hi = t - (t - coords)
    lo = coords - hi
    err = ((hi * _E6_HI - p) + hi * _E6_LO + lo * _E6_HI) + lo * _E6_LO   # exact coords*1e6 - p
    n = np.floor(p)
    frac = p - n
    up = (frac > 0.5) | ((frac == 0.5) & ((err > 0) | ((err == 0) & (np.mod(n, 2) == 1))))
    return (n + up) / 1e6


def round_geoms(geoms) -> list[dict]:
    """GeoJSON geometries with coordinates rounded to 6 decimals (about 0.1 m), converted in one batch.

    The coordinates are rounded as one numpy array before writing; rounding each number while re-reading the
    JSON took 4x as long (265 ms of a 340 ms map view).
    """
    if not len(geoms):
        return []
    rounded = shapely.transform(np.asarray(geoms, dtype=object), _round6)
    return json.loads("[" + ",".join(shapely.to_geojson(rounded)) + "]")


def round_geom(g) -> dict:
    return round_geoms([g])[0]


def info(st: Store, i: int) -> dict:
    r, g = st.rows[i], st.geoms[i]
    c = g.centroid
    district = NAMES["district"].get(r["lgd_district_code"], r["lgd_district_code"])
    named = [(st.rows[j]["survey_number"], st.geoms[j]) for j in st.tree.query(g, predicate="touches")
             if j != i and st.rows[j]["lgd_village_code"] == r["lgd_village_code"]]
    around = [st.geoms[j] for j in st.tree.query(g, predicate="dwithin", distance=SHAPE_NEAR_DEG) if j != i]
    neighbours = sorted({n for n, _ in named}, key=lambda s: (len(s), s))[:NEIGHBOUR_LIMIT]
    kept = set(neighbours)
    return {
        "id": st.gid(i),
        "district": district,
        "taluk": NAMES["taluk"].get(r["lgd_taluk_code"], r["lgd_taluk_code"]),
        "village": NAMES["village"].get(r["lgd_village_code"]) or f"Unknown (code {r['lgd_village_code']})",
        "lgd_district": r["lgd_district_code"], "lgd_taluk": r["lgd_taluk_code"], "lgd": r["lgd_village_code"],
        "survey_no": r["survey_number"], "subdiv": r["sub_division"] or "",
        # TN revenue codes, the same values as the eservices.tn.gov.in district / taluk / village lists
        "rev_codes": {"district": r.get("district_code") or "", "taluk": r.get("taluk_code") or "",
                      "village": r.get("village_code") or ""},
        "centroid": [round(c.y, 6), round(c.x, 6)],
        "area_sqm": round(area_m2(g), 1),
        "neighbours": neighbours,
        "boundaries": adjoining.by_side(g, [x for x in named if x[0] in kept]),
        "shape": plot_shape.shape_of(g, around),
        "road_widening": st.rw.check(i, g),
        "water": merge_water(TNGIS_WATER.check(g), WATER.check(g)),
        "groundwater": GW.check(c.y, c.x),
        "burial": BURIAL.check(g),
        "power": POWER.check(g),
        "nearby": NEARBY.check(g),
        "tasmac": TASMAC.check(g, district),
        "flood": FLOOD.check(g),
        "soil": SOIL.check(c.y, c.x),
        **{name: ZONES.check(g, name) for name in ZONE_CHECKS},
        **{name: TNGIS_ZONES.check(g, name) for name in TNGIS_ZONE_CHECKS},
        **{name: HERITAGE.check(g, name) for name in HERITAGE_CHECKS},
        "local_body": LOCAL_BODIES.check(g),
        "approvals": APPROVALS.check(NAMES["village"].get(r["lgd_village_code"]) or "", district, r["survey_number"],
                                     r["sub_division"] or ""),
        "acquisition": ACQUISITION.check(NAMES["village"].get(r["lgd_village_code"]) or "", district,
                                         r["survey_number"], r["sub_division"] or ""),
        "geometry": round_geom(g),
    }


class RawJSON(bytes):
    """An answer that is already JSON text; send_json writes it as it is."""


def _js(x) -> str:
    """One JSON value (a string or number from a plot row)."""
    return _js_str(x) if isinstance(x, str) else json.dumps(x)


def parcels_in(bbox: list[float], limit: int = PARCEL_LIMIT) -> RawJSON:
    """Plots in view as GeoJSON text. Each shape's GeoJSON from GEOS goes into the answer as it is: parsing it
    into Python objects and writing it out again took two thirds of the time of a 9,000-plot view."""
    parts, n, truncated = [], 0, False
    for code in REG.codes_for_bbox(bbox)[:REG.max_loaded]:      # never load more districts than fit in memory
        st = REG.store(code)
        if st is None:
            continue
        idx = st.tree.query(box(*bbox), predicate="intersects")
        room = limit - n
        if len(idx) > room:
            idx, truncated = idx[:room], True
        if len(idx):
            shapes = shapely.to_geojson(shapely.transform(st.geoms[idx], _round6))
            val = st.rows.value if hasattr(st.rows, "value") else (lambda i, k: st.rows[i][k])
            for i, shp in zip(idx.tolist(), shapes.tolist()):
                parts.append(f'{{"type":"Feature","id":{st.gid(i)},"properties":{{"s":{_js(val(i, "survey_number"))},'
                             f'"v":{_js(val(i, "lgd_village_code"))},"rw":{st.rw.flag(i)}}},"geometry":{shp}}}')
            n += len(idx)
        if n >= limit:
            break
    return RawJSON(('{"type":"FeatureCollection","features":[' + ",".join(parts) + '],"truncated":'
                    + ("true" if truncated else "false") + "}").encode())


def parcel_at(lng: float, lat: float) -> dict | None:
    pt = Point(lng, lat)
    for code in REG.codes_for_point(lng, lat):
        st = REG.store(code)
        if st is None:
            continue
        hits = st.tree.query(pt, predicate="within")
        if not len(hits):
            hits = st.tree.query(pt, predicate="intersects")
        if len(hits):
            return info(st, int(min(hits, key=lambda j: st.geoms[j].area)))      # smallest of overlapping plots
    return None


def find(village: str, survey: str) -> dict | None:
    """The survey asked for, else its nearest parent in the snapshot (148/1A2 -> 148/1A, 148/1, 148)."""
    code = "all" if REG.mode == "single" else REG.village_district.get(village)
    st = REG.store(code) if code else None
    if st is None:
        return None
    lineage = survey_lineage(survey)
    for shown in lineage:
        ids = st.by_vs.get((village, shown))
        if ids:
            return {**info(st, ids[0]), "match": "exact" if shown == lineage[0] else "parent",
                    "requested": lineage[0], "shown": shown}
    return None


@lru_cache(maxsize=1)
def outlines_body() -> bytes:
    """District outlines (zoomed out, about 460 KB): the same for every request, so encoded once."""
    return _encode(REG.outlines)


def villages_geo(bbox: list[float], zoom: float) -> dict:
    if REG.mode == "statewide" and zoom < 9:
        return REG.outlines
    feats = []
    for code in REG.codes_for_bbox(bbox)[:OUTLINE_DISTRICTS]:
        feats += REG.villages(code).in_bbox(bbox)
        if len(feats) > OUTLINE_FEATURES:
            break
    return {"type": "FeatureCollection", "features": feats}


def search_villages(text: str) -> list[dict]:
    """Villages whose name or taluk contains the text, or whose LGD code equals it; name prefix matches first."""
    s = text.strip().lower()
    hits = (k for k in VILLAGE_KEYS if not s or s in k[0] or s == k[1] or s in k[2])
    top = heapq.nsmallest(VILLAGE_RESULTS, hits, key=lambda k: (s not in k[0], not k[0].startswith(s), k[3]["name"]))
    return [{**p, "taluk": VILLAGE_TALUK.get(p["code"], ""), "district": VILLAGE_DISTRICT.get(p["code"], "")}
            for *_, p in top]


def _encode(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


GZIP_MIN = 1024          # smaller answers are sent as they are
GZIP_LEVEL = 5           # about 16% of the size for map JSON; higher levels cost time for little gain


@lru_cache(maxsize=8)
def _gzipped(body: bytes) -> bytes:
    """gzip of a cached static body (roads, outlines), compressed once."""
    return gzip.compress(body, GZIP_LEVEL)


@lru_cache(maxsize=1)
def roads_body() -> bytes:
    """The /api/roads response (about 4 MB), static for the life of the process, encoded once."""
    return _encode({"highways": {"type": "FeatureCollection", "features": ROADS.highways},
                    "corridors": ROADS.corridor_fc, "stats": ROADS.stats()})


# /api/roads is encoded once at start-up; after that only its bytes are needed, not the highway and corridor
# shapes as Python lists (about 100 MB). The checks use ROADS.lines_m and the corridor buffers, which stay.
roads_body()
ROADS.highways, ROADS.corridor_fc = [], {"type": "FeatureCollection", "features": []}


def meta() -> dict:
    return {"source": SOURCE, "district": [d["name"] for d in DISTRICTS], "districts": DISTRICTS,
            "bbox": REG.total_bounds, "parcels": REG.total_parcels, "villages": len(VILLAGE_PROPS),
            "mode": REG.mode, "loaded": REG.loaded_codes()}


class BadRequest(ValueError):
    pass


def _number(q: dict, name: str, default: float | None = None) -> float:
    if name not in q and default is not None:
        return default
    try:
        x = float(q[name])
    except ValueError:
        raise BadRequest(f"parameter '{name}' must be a number.") from None
    if not math.isfinite(x):
        raise BadRequest(f"parameter '{name}' must be a finite number.")
    return x


def _bbox(q: dict) -> list[float]:
    try:
        b = [float(x) for x in q["bbox"].split(",")]
    except ValueError:
        b = []
    if len(b) != 4 or not all(map(math.isfinite, b)):
        raise BadRequest("parameter 'bbox' must be four numbers: west,south,east,north.")
    return b


ROUTES = {
    "/api/meta": lambda q: meta(),
    "/api/villagegeo": lambda q: villages_geo(_bbox(q), _number(q, "z", 12.0)),
    "/api/parcels": lambda q: parcels_in(_bbox(q)),
    "/api/tasmac": lambda q: TASMAC.in_bbox(_bbox(q)),
    "/api/parcel": lambda q: parcel_at(_number(q, "lng"), _number(q, "lat")),
    "/api/find": lambda q: find(q.get("village", ""), q.get("survey", "")),
    "/api/villages": lambda q: search_villages(q.get("q", "")),
    "/api/nearby-railway": lambda q: railway_db.nearby_railway(
        _number(q, "lat"), _number(q, "lng"), q.get("district", "")
    ),
    "/api/railway-stations": lambda q: railway_db.stations_in_bbox(_bbox(q), q.get("type")),
    "/api/nearby-bus": lambda q: bus_db.nearby_bus(_number(q, "lat"), _number(q, "lng")),
    "/api/bus-stops": lambda q: bus_db.stops_in_bbox(_bbox(q), q.get("type")),
}


def bad_request_detail(e: Exception) -> str:
    if isinstance(e, KeyError):
        return f"Bad request: missing parameter {e}."
    if isinstance(e, BadRequest):
        return f"Bad request: {e}"
    return "Bad request: invalid parameter value."


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIST, **k)

    def end_headers(self):
        # A rebuilt frontend must show up on the next load.
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        if CORS_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", CORS_ORIGIN)
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else ""):
            super().log_message(fmt, *args)

    def _accepts_gzip(self) -> bool:
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _client_gone(self) -> bool:
        """True when the browser has closed the connection (a cancelled request still waiting for a thread)."""
        try:
            readable, _, _ = select.select([self.connection], [], [], 0)
            return bool(readable) and self.connection.recv(1, socket.MSG_PEEK) == b""
        except (OSError, ValueError):
            return True

    def send_json(self, obj, code=200, cache=None, body=None, static=False):
        """JSON answer, gzipped when the browser accepts it. static: body is a cached constant (gzip it once)."""
        if body is None:
            body = obj if isinstance(obj, RawJSON) else _encode(obj)
        zipped = len(body) >= GZIP_MIN and self._accepts_gzip()
        if zipped:
            body = _gzipped(body) if static else gzip.compress(body, GZIP_LEVEL)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        if cache:
            self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        try:
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionError, OSError):
            self.close_connection = True                    # the browser left; nothing to report

    def _docs(self, method, body=None):
        """Forward /api/docs/... to the document fetcher; True if the path was handled."""
        u = urlparse(self.path)
        if u.path == "/api/docs/status":
            self.send_json(fetcher_bridge.status())
            return True
        m = DOCS_PATH.match(u.path)
        if not m:
            return False
        return fetcher_bridge.handle(self, method, m.group(1), m.group(2), u.query, body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        limit = UPLOAD_LIMIT if self.path.startswith("/api/docs/upload/") else POST_LIMIT
        if n > limit:
            return self.send_json({"detail": "Request body too large."}, 413)
        body = self.rfile.read(n) if n else b"{}"
        if not self._docs("POST", body):
            self.send_json({"detail": "Not found."}, 404)

    def do_GET(self):
        if self.path.startswith("/api/docs/"):
            if not self._docs("GET"):
                self.send_json({"detail": "Not found."}, 404)
            return
        u = urlparse(self.path)
        if u.path == "/api/roads":
            return self.send_json(None, cache="public, max-age=3600", body=roads_body(), static=True)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/api/villagegeo" and REG.mode == "statewide":
            try:
                _bbox(q)                                    # still reject a malformed view, as villages_geo does
                if _number(q, "z", 12.0) < 9:
                    return self.send_json(None, body=outlines_body(), static=True)
            except (KeyError, ValueError) as e:
                return self.send_json({"detail": bad_request_detail(e)}, 400)
        route = ROUTES.get(u.path)
        if route is None:
            return self._static()
        if u.path in SKIP_IF_GONE and self._client_gone():
            self.close_connection = True
            return
        try:
            result = route(q)
        except railway_db.DataMissing as e:
            return self.send_json({"detail": str(e)}, 503)
        except (KeyError, ValueError) as e:
            return self.send_json({"detail": bad_request_detail(e)}, 400)
        return self.send_json(result)

    def _static(self):
        """The built React app; unknown paths fall back to index.html for client-side routes."""
        if not os.path.isfile(os.path.join(DIST, "index.html")):
            return self.send_json({"detail": "API only: the frontend is not built. Run `npm run build` in frontend/, "
                                             "or `npm run dev` there and open http://localhost:5173."}, 404)
        if not os.path.isfile(self.translate_path(urlparse(self.path).path)):
            self.path = "/index.html"
        return super().do_GET()


class PooledHTTPServer(ThreadingHTTPServer):
    """Requests run on a fixed pool of WORKERS threads; ThreadingHTTPServer starts a new thread for every request,
    without a limit, so a fast pan could pile up dozens of threads computing views nobody waits for."""

    def __init__(self, address, handler, workers: int = WORKERS):
        super().__init__(address, handler)
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="http")

    def process_request(self, request, client_address):
        self.pool.submit(self.process_request_thread, request, client_address)

    def server_close(self):
        super().server_close()
        self.pool.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Document fetcher (EC/Patta): {fetcher_bridge.FETCHER_URL}  (set FETCHER_URL to change)")
    print(f"API on http://localhost:{port}  ·  React app: http://localhost:5173 (npm run dev in frontend/)"
          + ("" if os.path.isdir(DIST) else "  [frontend/dist not built]"))
    PooledHTTPServer((os.environ.get("HOST", "127.0.0.1"), port), H).serve_forever()
