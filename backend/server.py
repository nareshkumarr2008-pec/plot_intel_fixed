"""PlotChoice demo API (backend).

  python3 server.py            -> http://localhost:8000   (API; also serves ../frontend/dist if it has been built)

The React app lives in ../frontend. In development run it with `npm run dev` (http://localhost:5173);
Vite proxies /api to this server. For one-port use: `npm run build` in ../frontend, then open this server.

Endpoints
  GET /api/meta                         source info, district, bbox
  GET /api/parcels?bbox=w,s,e,n         survey polygons in view (GeoJSON, capped)
  GET /api/parcel?lng=..&lat=..         the parcel containing a point (+ neighbours)
  GET /api/find?village=CODE&survey=NO  look up a survey number in a village
  GET /api/villages?q=text              village search (name or LGD code)
  GET /api/roads                        NH centre lines + modelled widening corridors
  GET|POST /api/docs/{ec,patta,fmb}/... forwarded to your document fetcher (fetcher_bridge.py)
Static: only ../frontend/dist (the built React app) - never this folder's data or settings files.

Data: data/parcels.parquet built by tools/build_demo_data.py from the TNGIS
cadastral snapshot. Swap this file for a PostGIS query when you go to production.
"""
import json, math, os, re
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely.geometry import Point, box, mapping, shape
from roads import RoadWidening
from parcel_store import Registry
from environment import BurialGrounds, Groundwater, Nearby, PowerLines, TasmacShops, WaterBodies
import fetcher_bridge

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DIST = os.path.join(os.path.dirname(HERE), "frontend", "dist")      # built React app (npm run build)
CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "")                     # only if the frontend is hosted on another origin
SOURCE = "TNGIS cadastral snapshot (via DataMeet / ramSeraph indian_cadastrals) — demo only"

def load_json(name):
    """Data files are UTF-8. Files built on Windows by an older build script may be in the
    Windows code page (cp1252) - read those too instead of failing."""
    raw = open(os.path.join(DATA, name), "rb").read()
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


REG = Registry(DATA)            # statewide (districts on demand) or single-file mode
NAMES = load_json("names.json")

if REG.mode == "single":
    S0 = REG.single
    VILLAGES = REG.villages_all.features
    VILLAGE_PROPS = [f["properties"] for f in VILLAGES]
    VILLAGE_TALUK = {}
    for r in S0.rows:
        VILLAGE_TALUK.setdefault(r["lgd_village_code"], NAMES["taluk"].get(r["lgd_taluk_code"], ""))
    VILLAGE_DISTRICT = {f["properties"]["code"]: NAMES["district"].get(f["properties"].get("d"), "") for f in VILLAGES}
else:
    VILLAGE_PROPS = REG.village_index
    VILLAGE_TALUK = {v["code"]: v.get("t", "") for v in VILLAGE_PROPS}
    VILLAGE_DISTRICT = {v["code"]: NAMES["district"].get(v.get("d"), "") for v in VILLAGE_PROPS}


def _district_extents():
    """bbox per district from its village outlines, ignoring stray mis-coded villages far away."""
    groups = {}
    for p in VILLAGE_PROPS:
        if p.get("n", 0) >= 10 and p.get("d"):
            groups.setdefault(p["d"], []).append((p["lng"], p["lat"]))
    out = []
    for code, vs in groups.items():
        mx = float(np.median([v[0] for v in vs])); my = float(np.median([v[1] for v in vs]))
        # village centre points (not outlines: an outline can include stray parcels far away)
        near = [v for v in vs if abs(v[0] - mx) < 0.8 and abs(v[1] - my) < 0.8]
        pad = 0.03
        b = [min(x[0] for x in near) - pad, min(x[1] for x in near) - pad,
             max(x[0] for x in near) + pad, max(x[1] for x in near) + pad]
        out.append({"code": code, "name": NAMES["district"].get(code, code),
                    "bbox": [round(x, 4) for x in b], "villages": len(vs)})
    return sorted(out, key=lambda d: d["name"])


DISTRICTS = REG.districts if REG.mode == "statewide" else _district_extents()
TOTAL_BOUNDS = REG.total_bounds
print(f"{REG.total_parcels:,} parcels, {len(VILLAGE_PROPS):,} villages ({REG.mode} mode)")
# national highways + modelled corridors for the map layer (no plots needed)
ROADS = RoadWidening(DATA, [], [], shapely.STRtree([]))
REG.shared_roads = ROADS                     # districts reuse these corridors instead of rebuilding them
print(f"Road widening: {len(ROADS.lines_m)} national highways")
WATER = WaterBodies(DATA)
GW = Groundwater(DATA)
BURIAL = BurialGrounds(DATA)
POWER = PowerLines(DATA)
NEARBY = Nearby(DATA)
print(f"Nearby places: {NEARBY.stats()}")
TASMAC = TasmacShops(DATA)
print(f"Water bodies: {WATER.stats()} · Groundwater: {GW.stats()} · Burial grounds: {BURIAL.stats()} · Power: {POWER.stats()}")
print(f"TASMAC shops: {TASMAC.stats()}")


def area_m2(g):
    lat = g.centroid.y
    return g.area * (111320.0 ** 2) * math.cos(math.radians(lat))


def round_geom(g):
    return json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 6))


def info(st, i, lng=None, lat=None):
    r, g = st.rows[i], st.geoms[i]
    c = g.centroid
    district = NAMES["district"].get(r["lgd_district_code"], r["lgd_district_code"])
    neigh = st.tree.query(g, predicate="touches")
    neighbours = sorted({st.rows[j]["survey_number"] for j in neigh if j != i
                         and st.rows[j]["lgd_village_code"] == r["lgd_village_code"]},
                        key=lambda s: (len(s), s))
    return {
        "id": st.gid(i),
        "district": district,
        "taluk": NAMES["taluk"].get(r["lgd_taluk_code"], r["lgd_taluk_code"]),
        "village": NAMES["village"].get(r["lgd_village_code"]) or f"Unknown (code {r['lgd_village_code']})",
        "lgd_district": r["lgd_district_code"], "lgd_taluk": r["lgd_taluk_code"], "lgd": r["lgd_village_code"],
        "survey_no": r["survey_number"], "subdiv": r["sub_division"] or "",
        # TN revenue codes (same as eservices.tn.gov.in district/taluk/village values, e.g. 22 / 14 / 036)
        "rev_codes": {"district": r.get("district_code") or "", "taluk": r.get("taluk_code") or "",
                      "village": r.get("village_code") or ""},
        "centroid": [round(c.y, 6), round(c.x, 6)],
        "area_sqm": round(area_m2(g), 1),
        "neighbours": neighbours[:20],
        "road_widening": st.rw.check(i, g),
        "water": WATER.check(g),
        "groundwater": GW.check(c.y, c.x),
        "burial": BURIAL.check(g),
        "power": POWER.check(g),
        "nearby": NEARBY.check(g),
        "tasmac": TASMAC.check(g, district),
        "geometry": round_geom(g),
    }


def parcels_in(bbox, limit=9000):
    feats, truncated = [], False
    for code in REG.codes_for_bbox(bbox)[:REG.max_loaded]:      # never load more districts than fit in memory
        st = REG.store(code)
        if st is None:
            continue
        idx = st.tree.query(box(*bbox), predicate="intersects")
        room = limit - len(feats)
        if len(idx) > room:
            idx, truncated = idx[:room], True
        feats += [{"type": "Feature", "id": st.gid(i),
                   "properties": {"s": st.rows[i]["survey_number"], "v": st.rows[i]["lgd_village_code"], "rw": st.rw.flag(int(i))},
                   "geometry": round_geom(st.geoms[i])} for i in idx]
        if len(feats) >= limit:
            break
    return {"type": "FeatureCollection", "features": feats, "truncated": truncated}


def parcel_at(lng, lat):
    pt = Point(lng, lat)
    for code in REG.codes_for_point(lng, lat):
        st = REG.store(code)
        if st is None:
            continue
        hits = list(st.tree.query(pt, predicate="within")) or list(st.tree.query(pt, predicate="intersects"))
        if hits:
            i = min(hits, key=lambda j: st.geoms[j].area)      # smallest if overlaps
            return info(st, int(i), lng, lat)
    return None


def find(village, survey):
    code = "all" if REG.mode == "single" else REG.village_district.get(village)
    if not code:
        return None
    st = REG.store(code)
    ids = st.by_vs.get((village, re.sub(r"\s+", "", survey.upper())), []) if st else []
    return info(st, ids[0]) if ids else None


def villages_geo(bbox, zoom):
    """Village outlines for the view; district outlines when zoomed far out in statewide mode."""
    if REG.mode == "statewide" and zoom < 9:
        return REG.outlines
    feats = []
    for code in REG.codes_for_bbox(bbox)[:6]:
        feats += REG.villages(code).in_bbox(bbox)
        if len(feats) > 4000:
            break
    return {"type": "FeatureCollection", "features": feats}


_CACHE = {}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIST, **k)

    def end_headers(self):
        # Let the browser re-check the built app on every load (a rebuilt frontend must show up at once).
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

    def send_json(self, obj, code=200, cache=None, body=None):
        if body is None:
            body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cache:
            self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _docs(self, method, body=None):
        """/api/docs/... -> document fetcher (EC, Patta). Returns True if handled."""
        u = urlparse(self.path)
        if u.path == "/api/docs/status":
            self.send_json(fetcher_bridge.status()); return True
        m = re.match(r"^/api/docs/(ec|patta|fmb|report|upload|areg|tslr|waqf|tngis|guideline)/(.+)$", u.path)
        if not m:
            return False
        return fetcher_bridge.handle(self, method, m.group(1), m.group(2), u.query, body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        limit = 22_000_000 if self.path.startswith("/api/docs/upload/") else 64_000   # uploads: ~15 MB file as base64
        if n > limit:
            return self.send_json({"detail": "request too large"}, 413)
        body = self.rfile.read(n) if n else b"{}"
        if not self._docs("POST", body):
            self.send_json({"detail": "not found"}, 404)

    def do_GET(self):
        if self.path.startswith("/api/docs/"):
            if not self._docs("GET"):
                self.send_json({"detail": "not found"}, 404)
            return
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/api/meta":
                return self.send_json({"source": SOURCE, "district": [d["name"] for d in DISTRICTS], "districts": DISTRICTS,
                                       "bbox": TOTAL_BOUNDS, "parcels": REG.total_parcels, "villages": len(VILLAGE_PROPS),
                                       "mode": REG.mode, "loaded": REG.loaded_codes()})
            if u.path == "/api/roads":
                # Static for the life of the process (about 4 MB): encode once, let browsers keep it for an hour.
                if "roads" not in _CACHE:
                    _CACHE["roads"] = json.dumps({"highways": {"type": "FeatureCollection", "features": ROADS.highways},
                                                  "corridors": ROADS.corridor_fc, "stats": ROADS.stats()},
                                                 ensure_ascii=False, separators=(",", ":")).encode()
                return self.send_json(None, cache="public, max-age=3600", body=_CACHE["roads"])
            if u.path == "/api/villagegeo":
                b = [float(x) for x in q["bbox"].split(",")]
                return self.send_json(villages_geo(b, float(q.get("z", 12))))
            if u.path == "/api/parcels":
                b = [float(x) for x in q["bbox"].split(",")]
                return self.send_json(parcels_in(b))
            if u.path == "/api/tasmac":                    # TASMAC shop points in view, for the map layer
                b = [float(x) for x in q["bbox"].split(",")]
                return self.send_json(TASMAC.in_bbox(b))
            if u.path == "/api/parcel":
                return self.send_json(parcel_at(float(q["lng"]), float(q["lat"])))
            if u.path == "/api/find":
                return self.send_json(find(q.get("village", ""), q.get("survey", "")))
            if u.path == "/api/villages":
                s = q.get("q", "").strip().lower()
                out = [p for p in VILLAGE_PROPS
                       if not s or s in p["name"].lower() or s == p["code"].lower()
                       or s in VILLAGE_TALUK.get(p["code"], "").lower()]           # taluk name finds its villages too
                out.sort(key=lambda p: (s not in p["name"].lower(), not p["name"].lower().startswith(s), p["name"]))
                return self.send_json([{**p, "taluk": VILLAGE_TALUK.get(p["code"], ""),
                                        "district": VILLAGE_DISTRICT.get(p["code"], "")} for p in out[:40]])
        except (KeyError, ValueError) as e:
            return self.send_json({"error": f"bad request: {e}"}, 400)
        return self._static()

    def _static(self):
        """Serve the built React app; unknown paths fall back to index.html (client-side app)."""
        if not os.path.isfile(os.path.join(DIST, "index.html")):
            return self.send_json({"detail": "API only: the frontend is not built. Run `npm run dev` in frontend/ "
                                             "(http://localhost:5173) or `npm run build` there."}, 404)
        if not os.path.isfile(self.translate_path(urlparse(self.path).path)):
            self.path = "/index.html"
        return super().do_GET()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Document fetcher (EC/Patta): {fetcher_bridge.FETCHER_URL}  (set FETCHER_URL to change)")
    print(f"API on http://localhost:{port}  ·  React app: http://localhost:5173 (npm run dev in frontend/)"
          + ("" if os.path.isdir(DIST) else "  [frontend/dist not built]"))
    ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), port), H).serve_forever()