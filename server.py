"""PlotChoice demo API + static file server.

  python3 server.py            -> http://localhost:8000

Endpoints
  GET /api/meta                         source info, district, bbox
  GET /api/parcels?bbox=w,s,e,n         survey polygons in view (GeoJSON, capped)
  GET /api/parcel?lng=..&lat=..         the parcel containing a point (+ neighbours)
  GET /api/find?village=CODE&survey=NO  look up a survey number in a village
  GET /api/villages?q=text              village search (name or LGD code)
  GET /api/roads                        NH centre lines + modelled widening corridors
  GET|POST /api/docs/{ec,patta,fmb}/... forwarded to your document fetcher (fetcher_bridge.py)
Static: everything in this folder (index.html, data/villages.geojson, ...)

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
from environment import BurialGrounds, Groundwater, PowerLines, TasmacShops, WaterBodies
import fetcher_bridge

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SOURCE = "TNGIS cadastral snapshot (via DataMeet / ramSeraph indian_cadastrals) — demo only"

print("Loading parcels…")
_t = pq.read_table(os.path.join(DATA, "parcels.parquet"))
ROWS = _t.drop_columns(["geometry"]).to_pylist()
GEOMS = shapely.make_valid(shapely.from_wkb(_t.column("geometry").to_pylist()))
TREE = shapely.STRtree(GEOMS)
def load_json(name):
    """Data files are UTF-8. Files built on Windows by an older build script may be in the
    Windows code page (cp1252) - read those too instead of failing."""
    raw = open(os.path.join(DATA, name), "rb").read()
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


NAMES = load_json("names.json")
VILLAGES = load_json("villages.geojson")["features"]
BY_VILLAGE_SURVEY, VILLAGE_TALUK = {}, {}
for i, r in enumerate(ROWS):
    key = (r["lgd_village_code"], re.sub(r"\s+", "", (r["survey_number"] or "").upper()))
    BY_VILLAGE_SURVEY.setdefault(key, []).append(i)
    VILLAGE_TALUK.setdefault(r["lgd_village_code"], NAMES["taluk"].get(r["lgd_taluk_code"], ""))
TOTAL_BOUNDS = [round(x, 5) for x in shapely.total_bounds(GEOMS)]


def _district_extents():
    """bbox per district from its village outlines, ignoring stray mis-coded villages far away."""
    groups = {}
    for f in VILLAGES:
        p = f["properties"]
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


DISTRICTS = _district_extents()
VILLAGE_DISTRICT = {f["properties"]["code"]: NAMES["district"].get(f["properties"].get("d"), "") for f in VILLAGES}
print(f"Loaded {len(ROWS):,} parcels, {len(VILLAGES)} villages")
print("Computing road-widening corridors…")
RW = RoadWidening(DATA, ROWS, GEOMS, TREE)
print(f"Road widening: {RW.stats()}")
WATER = WaterBodies(DATA)
GW = Groundwater(DATA)
BURIAL = BurialGrounds(DATA)
POWER = PowerLines(DATA)
TASMAC = TasmacShops(DATA)
print(f"Water bodies: {WATER.stats()} · Groundwater: {GW.stats()} · Burial grounds: {BURIAL.stats()} · Power: {POWER.stats()}")
print(f"TASMAC shops: {TASMAC.stats()}")


def area_m2(g):
    lat = g.centroid.y
    return g.area * (111320.0 ** 2) * math.cos(math.radians(lat))


def round_geom(g):
    return json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 6))


def info(i, lng=None, lat=None):
    r, g = ROWS[i], GEOMS[i]
    c = g.centroid
    district = NAMES["district"].get(r["lgd_district_code"], r["lgd_district_code"])
    neigh = TREE.query(g, predicate="touches")
    neighbours = sorted({ROWS[j]["survey_number"] for j in neigh if j != i
                         and ROWS[j]["lgd_village_code"] == r["lgd_village_code"]},
                        key=lambda s: (len(s), s))
    return {
        "id": int(i),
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
        "road_widening": RW.check(i, g),
        "water": WATER.check(g),
        "groundwater": GW.check(c.y, c.x),
        "burial": BURIAL.check(g),
        "power": POWER.check(g),
        "tasmac": TASMAC.check(g, district),
        "geometry": round_geom(g),
    }


def parcels_in(bbox, limit=9000):
    idx = TREE.query(box(*bbox), predicate="intersects")[:limit]
    feats = [{"type": "Feature", "id": int(i),
              "properties": {"s": ROWS[i]["survey_number"], "v": ROWS[i]["lgd_village_code"], "rw": RW.flag(int(i))},
              "geometry": round_geom(GEOMS[i])} for i in idx]
    return {"type": "FeatureCollection", "features": feats, "truncated": len(idx) >= limit}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def end_headers(self):
        # Always let the browser check for a newer copy of the page and data files
        # (after add_district.py, an old cached data/villages.geojson would hide new villages).
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else ""):
            super().log_message(fmt, *args)

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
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
                                       "bbox": TOTAL_BOUNDS, "parcels": len(ROWS), "villages": len(VILLAGES)})
            if u.path == "/api/roads":
                return self.send_json({"highways": {"type": "FeatureCollection", "features": RW.highways},
                                       "corridors": RW.corridor_fc, "stats": RW.stats()})
            if u.path == "/api/parcels":
                b = [float(x) for x in q["bbox"].split(",")]
                return self.send_json(parcels_in(b))
            if u.path == "/api/tasmac":                    # TASMAC shop points in view, for the map layer
                b = [float(x) for x in q["bbox"].split(",")]
                return self.send_json(TASMAC.in_bbox(b))
            if u.path == "/api/parcel":
                lng, lat = float(q["lng"]), float(q["lat"])
                hits = TREE.query(Point(lng, lat), predicate="within")
                hits = [i for i in hits] or list(TREE.query(Point(lng, lat), predicate="intersects"))
                if not hits:
                    return self.send_json(None)
                i = min(hits, key=lambda j: GEOMS[j].area)  # smallest if overlaps
                return self.send_json(info(int(i), lng, lat))
            if u.path == "/api/find":
                key = (q.get("village", ""), re.sub(r"\s+", "", q.get("survey", "").upper()))
                ids = BY_VILLAGE_SURVEY.get(key, [])
                return self.send_json(info(ids[0]) if ids else None)
            if u.path == "/api/villages":
                s = q.get("q", "").strip().lower()
                out = [f["properties"] for f in VILLAGES
                       if not s or s in f["properties"]["name"].lower() or s == f["properties"]["code"].lower()
                       or s in VILLAGE_TALUK.get(f["properties"]["code"], "").lower()]           # taluk name finds its villages too
                out.sort(key=lambda p: (s not in p["name"].lower(), not p["name"].lower().startswith(s), p["name"]))
                return self.send_json([{**p, "taluk": VILLAGE_TALUK.get(p["code"], ""),
                                        "district": VILLAGE_DISTRICT.get(p["code"], "")} for p in out[:40]])
        except (KeyError, ValueError) as e:
            return self.send_json({"error": f"bad request: {e}"}, 400)
        return super().do_GET()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Document fetcher (EC/Patta): {fetcher_bridge.FETCHER_URL}  (set FETCHER_URL to change)")
    print(f"Open http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()