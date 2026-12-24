"""Build backend/data/places_extra.json: TN LGD revenue villages missing from the rural cadastral snapshot
plus OSM Tamil Nadu urban suburbs, towns, neighbourhoods, and unmapped localities.

Run once after building data/districts/:
  python backend/tools/build_extra_places.py
"""
import collections
import csv
import json
import math
import os
import re
import sqlite3
import time

import osmium
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon, shape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DL = os.path.join(ROOT, "downloads")

ALLOWED_KINDS = (
    "city", "town", "suburb", "quarter", "neighbourhood",
    "village", "hamlet", "locality", "isolated_dwelling",
)
RF_RE = re.compile(r"(\bR\.?\s*F\.?\b|\bforest\b|\breserve\b)", re.I)
LB_PREFIX_RE = re.compile(r"^\d+[\s.\-]+")
TASMAC_VILLAGE_RE = re.compile(r"\b([A-Za-z][A-Za-z.\s]{2,28}?)\s+Village\b", re.I)
RAIL_SKIP_RE = re.compile(r"\b(gate|crossing|cabin|yard|bridge|halt|works|depot|siding|shed)\b", re.I)


def norm_key(s: str) -> str:
    s = re.sub(r"\([^)]*\)", "", str(s or "").lower())
    s = re.sub(r"[^a-z0-9]", "", s)
    return s


def phonetic_key(s: str) -> str:
    s = norm_key(s)
    for src, dst in (("zh", "l"), ("sh", "s"), ("th", "d"), ("dh", "d"),
                     ("kh", "k"), ("gh", "g"), ("bh", "b"), ("ph", "p"),
                     ("ee", "i"), ("oo", "u"), ("aa", "a")):
        s = s.replace(src, dst)
    s = s.replace("p", "b").replace("t", "d").replace("y", "i")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s


def fill_holes(g):
    if g.geom_type == "Polygon":
        return Polygon(g.exterior)
    if g.geom_type == "MultiPolygon":
        return MultiPolygon([Polygon(p.exterior) for p in g.geoms])
    return g


def clean_taluk(t: str) -> str:
    t = str(t or "").strip()
    if not t or t == "99999" or t.startswith("is_fmb"):
        return ""
    return t


def main():
    t0 = time.time()
    vi = json.load(open(os.path.join(DATA, "villages_index.json"), encoding="utf-8"))
    di = json.load(open(os.path.join(DATA, "districts", "index.json"), encoding="utf-8"))["districts"]
    outlines = json.load(open(os.path.join(DATA, "districts", "outlines.geojson"), encoding="utf-8"))

    dist_by_name = {d["name"].lower(): d for d in di}
    dist_by_code = {d["code"]: d for d in di}
    vi_codes = {v["code"] for v in vi}

    # Index existing cadastral villages per district for taluk lookup, centroids, and dedup
    by_dist = collections.defaultdict(list)
    taluk_pts = collections.defaultdict(list)
    for v in vi:
        d = str(v["d"])
        tl = clean_taluk(v.get("t", ""))
        by_dist[d].append((v["lng"], v["lat"], tl, v["name"], v["code"]))
        if tl:
            taluk_pts[(d, tl.lower())].append((v["lng"], v["lat"]))

    def taluk_centroid(dcode: str, taluk: str):
        pts = taluk_pts.get((dcode, taluk.lower()))
        if pts:
            return (round(sum(p[0] for p in pts) / len(pts), 6),
                    round(sum(p[1] for p in pts) / len(pts), 6))
        d = dist_by_code.get(dcode)
        if d and d.get("bbox"):
            b = d["bbox"]
            return round((b[0] + b[2]) / 2, 6), round((b[1] + b[3]) / 2, 6)
        return 78.65, 11.12

    def nearest_taluk(dcode: str, lng: float, lat: float) -> str:
        best_d2, best_t = 1e9, ""
        for vx, vy, vt, _, _ in by_dist.get(dcode, ()):
            if not vt:
                continue
            d2 = (vx - lng) ** 2 + (vy - lat) ** 2
            if d2 < best_d2:
                best_d2, best_t = d2, vt
        return best_t

    # 1. Extract OSM place=* nodes inside Tamil Nadu outlines (filled holes + ~1.5 km coastal margin)
    exact_geoms = []
    buf_geoms = []
    for f in outlines["features"]:
        fg = fill_holes(shape(f["geometry"]))
        exact_geoms.append((f["properties"]["code"], f["properties"]["name"], fg))
        buf_geoms.append((f["properties"]["code"], f["properties"]["name"], fg.buffer(0.015)))
    tree = shapely.STRtree([g[2] for g in buf_geoms])

    osm_places = []
    osm_by_dist_key = collections.defaultdict(list)
    pbf = os.path.join(DL, "southern-zone-latest.osm.pbf")
    if os.path.exists(pbf):
        proc = (osmium.FileProcessor(pbf)
                .with_filter(osmium.filter.EntityFilter(osmium.osm.NODE))
                .with_filter(osmium.filter.KeyFilter("place")))
        for obj in proc:
            if not obj.location.valid():
                continue
            lat, lon = obj.location.lat, obj.location.lon
            if not (8.0 <= lat <= 13.65 and 76.2 <= lon <= 80.4):
                continue
            kind = obj.tags.get("place")
            if kind not in ALLOWED_KINDS:
                continue
            name = (obj.tags.get("name:en") or obj.tags.get("name") or "").strip()
            if not name or not any("a" <= c.lower() <= "z" for c in name):
                continue
            st = (obj.tags.get("addr:state") or obj.tags.get("is_in:state") or "").lower()
            if st and "tamil" not in st and st != "tn":
                continue
            pt = Point(lon, lat)
            hits = tree.query(pt, predicate="intersects")
            if not len(hits):
                continue
            if len(hits) == 1:
                idx = int(hits[0])
            else:
                exact = [int(i) for i in hits if exact_geoms[int(i)][2].intersects(pt)]
                idx = exact[0] if exact else min((int(i) for i in hits),
                                                 key=lambda i: exact_geoms[i][2].distance(pt))
            dcode, dname, _ = buf_geoms[idx]
            item = {
                "code": f"OSM:{obj.id}",
                "name": name,
                "n": 0,
                "d": dcode,
                "district": dname,
                "lng": round(lon, 6),
                "lat": round(lat, 6),
                "kind": kind,
                "source": "osm",
            }
            osm_places.append(item)
            osm_by_dist_key[(dcode, phonetic_key(name))].append(item)

    # Track existing phonetic locations per district so we never add near-duplicates of mapped villages
    seen_pts = collections.defaultdict(list)
    for v in vi:
        seen_pts[(str(v["d"]), phonetic_key(v["name"]))].append((v["lng"], v["lat"], norm_key(v["name"])))

    def is_duplicate(dcode: str, name: str, lng: float, lat: float) -> bool:
        pk = phonetic_key(name)
        nk = norm_key(name)
        for ex, ey, enk in seen_pts.get((dcode, pk), ()):
            # Same exact normalized name within ~6 km OR same phonetic key within ~4 km
            dist2 = (ex - lng) ** 2 + (ey - lat) ** 2
            if (enk == nk and dist2 < 0.0036) or dist2 < 0.0016:
                return True
        return False

    extras = []

    # 2. Add missing non-RF TN LGD revenue villages/towns from village-directory.csv
    vd_path = os.path.join(DL, "village-directory.csv")
    seen_lgd = set()
    if os.path.exists(vd_path):
        with open(vd_path, encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                if str(r.get("State code", "")).strip() != "33":
                    continue
                code = str(r.get("Village code") or "").strip()
                if not code or code in vi_codes or code in seen_lgd:
                    continue
                name = str(r.get("Village Name(In English)") or "").strip()
                if not name or RF_RE.search(name):
                    continue
                d_raw = str(r.get("District Name(In English)") or "").strip().lower()
                d_info = dist_by_name.get(d_raw)
                if not d_info:
                    continue
                dcode = d_info["code"]
                taluk = str(r.get("Subdistrict Name(In English)") or "").strip().title()
                seen_lgd.add(code)
                # Prefer OSM coordinates for the same village in this district
                matches = osm_by_dist_key.get((dcode, phonetic_key(name)), ())
                if matches:
                    lng, lat = matches[0]["lng"], matches[0]["lat"]
                else:
                    lng, lat = taluk_centroid(dcode, taluk)
                extras.append({
                    "code": code,
                    "name": name,
                    "n": 0,
                    "d": dcode,
                    "lng": lng,
                    "lat": lat,
                    "t": taluk,
                    "district": d_info["name"],
                    "source": "lgd",
                })
                seen_pts[(dcode, phonetic_key(name))].append((lng, lat, norm_key(name)))

    # 3. Add OSM urban suburbs, towns, neighbourhoods, hamlets, localities and remaining places
    kind_rank = {"city": 0, "town": 1, "suburb": 2, "quarter": 3, "neighbourhood": 4,
                 "village": 5, "hamlet": 6, "locality": 7, "isolated_dwelling": 8}
    osm_places.sort(key=lambda x: (kind_rank.get(x["kind"], 9), x["name"]))
    for item in osm_places:
        dcode, name, lng, lat = item["d"], item["name"], item["lng"], item["lat"]
        if is_duplicate(dcode, name, lng, lat):
            continue
        item["t"] = nearest_taluk(dcode, lng, lat)
        extras.append({
            "code": item["code"],
            "name": name,
            "n": 0,
            "d": dcode,
            "lng": lng,
            "lat": lat,
            "t": item["t"],
            "district": item["district"],
            "source": "osm",
        })
        seen_pts[(dcode, phonetic_key(name))].append((lng, lat, norm_key(name)))

    # 4. Add well-known TN SRO town centres (e.g. T. Nagar, Red Hills) absent from LGD & OSM node dumps
    #    using local railway/bus stop coordinates inside the matching district's bbox.
    ec_path = os.path.join(ROOT, "fetcher", "data", "ec_tn_hierarchy.json")
    bus_path = os.path.join(DATA, "bus.db")
    if os.path.exists(ec_path) and os.path.exists(bus_path):
        ec = json.load(open(ec_path, encoding="utf-8"))
        bcon = sqlite3.connect(bus_path)
        sro_seen = set()
        # Aliases for compressed SRO labels (e.g. T.Nagar -> T. Nagar, Redhills -> Red Hills)
        sro_alias = {
            "t.nagar": "T. Nagar",
            "thiyagaraya nagar": "T. Nagar",
            "redhills": "Red Hills",
            "thirukazhukundram": "Thirukalukundram",
        }
        for z in ec.values():
            for rd in z.get("districts", {}).values():
                for sro in rd.get("sros", {}).values():
                    raw = str(sro.get("label") or "").strip()
                    clean = re.sub(r"(_closed|\bjoint\b.*|\(.*\))$", "", raw, flags=re.I).strip()
                    clean = sro_alias.get(clean.lower(), clean)
                    if not clean or len(clean) < 3 or clean.lower() in sro_seen:
                        continue
                    sro_seen.add(clean.lower())
                    pk = phonetic_key(clean)
                    rows = bcon.execute(
                        "SELECT lat, lng FROM bus_stops WHERE LOWER(name) LIKE ? AND lat BETWEEN 8.0 AND 13.65 AND lng BETWEEN 76.2 AND 80.4 LIMIT 10",
                        (f"%{clean.lower()}%",),
                    ).fetchall()
                    if not rows:
                        continue
                    lat = round(sum(r[0] for r in rows) / len(rows), 6)
                    lng = round(sum(r[1] for r in rows) / len(rows), 6)
                    pt = Point(lng, lat)
                    hits = tree.query(pt, predicate="intersects")
                    if not len(hits):
                        continue
                    idx = int(hits[0]) if len(hits) == 1 else min((int(i) for i in hits), key=lambda i: exact_geoms[i][2].distance(pt))
                    dcode, dname, _ = buf_geoms[idx]
                    if is_duplicate(dcode, clean, lng, lat) or (dcode, pk) in seen_pts:
                        continue
                    extras.append({
                        "code": f"SRO:{re.sub(r'[^A-Za-z0-9]+', '_', clean).strip('_')}",
                        "name": clean,
                        "n": 0,
                        "d": dcode,
                        "lng": lng,
                        "lat": lat,
                        "t": nearest_taluk(dcode, lng, lat),
                        "district": dname,
                        "source": "osm",
                    })
                    seen_pts[(dcode, pk)].append((lng, lat, norm_key(clean)))
        bcon.close()

    # 5. Add missing TN village/town names found in tasmac_shops.json (e.g. Saravanampatti),
    #    railway stations inside TN outlines, and LGD Localbody (Panchayat / Town) names.
    tasmac_path = os.path.join(DATA, "tasmac_shops.json")
    if os.path.exists(tasmac_path):
        shops = json.load(open(tasmac_path, encoding="utf-8")).get("shops", [])
        ts_groups = collections.defaultdict(list)
        for s in shops:
            m = TASMAC_VILLAGE_RE.search(s.get("address", ""))
            if not m or s.get("lat") is None or s.get("lon") is None:
                continue
            nm = " ".join(m.group(1).split()).title()
            if len(nm) < 3 or len(nm.split()) > 3 or RF_RE.search(nm) or re.search(r"\b(complex|door|road|main|plot|no)\b|\d", nm, re.I):
                continue
            pt = Point(float(s["lon"]), float(s["lat"]))
            hits = tree.query(pt, predicate="intersects")
            if not len(hits):
                continue
            idx = int(hits[0]) if len(hits) == 1 else min((int(i) for i in hits), key=lambda i: exact_geoms[i][2].distance(pt))
            dcode, dname, _ = buf_geoms[idx]
            ts_groups[(dcode, dname, nm, clean_taluk(s.get("taluk", "")))].append((float(s["lon"]), float(s["lat"])))
        for (dcode, dname, nm, tl), pts in ts_groups.items():
            lng = round(sum(p[0] for p in pts) / len(pts), 6)
            lat = round(sum(p[1] for p in pts) / len(pts), 6)
            if is_duplicate(dcode, nm, lng, lat):
                continue
            extras.append({
                "code": f"DIR:{dcode}:{re.sub(r'[^A-Za-z0-9]+', '_', nm).strip('_')}",
                "name": nm,
                "n": 0,
                "d": dcode,
                "lng": lng,
                "lat": lat,
                "t": tl or nearest_taluk(dcode, lng, lat),
                "district": dname,
                "source": "lgd",
            })
            seen_pts[(dcode, phonetic_key(nm))].append((lng, lat, norm_key(nm)))

    rail_path = os.path.join(DATA, "railway.db")
    if os.path.exists(rail_path):
        rcon = sqlite3.connect(rail_path)
        for nm, lat, lng in rcon.execute(
            "SELECT name, lat, lng FROM railway_stations WHERE lat BETWEEN 8.0 AND 13.65 AND lng BETWEEN 76.2 AND 80.4"
        ).fetchall():
            nm = re.sub(r"\s+(Junction|Central|Town|Beach|Park|Fort|RS)\s*$", "", str(nm or "").strip(), flags=re.I).strip()
            if not nm or len(nm) < 3 or RAIL_SKIP_RE.search(nm):
                continue
            pt = Point(lng, lat)
            hits = tree.query(pt, predicate="intersects")
            if not len(hits):
                continue
            idx = int(hits[0]) if len(hits) == 1 else min((int(i) for i in hits), key=lambda i: exact_geoms[i][2].distance(pt))
            dcode, dname, _ = buf_geoms[idx]
            if is_duplicate(dcode, nm, lng, lat):
                continue
            extras.append({
                "code": f"RAIL:{dcode}:{re.sub(r'[^A-Za-z0-9]+', '_', nm).strip('_')}",
                "name": nm,
                "n": 0,
                "d": dcode,
                "lng": round(lng, 6),
                "lat": round(lat, 6),
                "t": nearest_taluk(dcode, lng, lat),
                "district": dname,
                "source": "osm",
            })
            seen_pts[(dcode, phonetic_key(nm))].append((lng, lat, norm_key(nm)))
        rcon.close()

    if os.path.exists(vd_path):
        lb_pts = collections.defaultdict(list)
        vi_by_code = {v["code"]: v for v in vi}
        with open(vd_path, encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                if str(r.get("State code", "")).strip() != "33":
                    continue
                lb = LB_PREFIX_RE.sub("", str(r.get("Localbody Name(In English)") or "").strip()).strip().title()
                if not lb or lb.lower() == "null" or len(lb) < 3 or RF_RE.search(lb):
                    continue
                d_info = dist_by_name.get(str(r.get("District Name(In English)") or "").strip().lower())
                if not d_info:
                    continue
                dcode = d_info["code"]
                tl = str(r.get("Subdistrict Name(In English)") or "").strip().title()
                vcode = str(r.get("Village code") or "").strip()
                vp = vi_by_code.get(vcode)
                pt = (vp["lng"], vp["lat"]) if vp else taluk_centroid(dcode, tl)
                lb_pts[(dcode, d_info["name"], tl, lb)].append(pt)
        for (dcode, dname, tl, lb), pts in lb_pts.items():
            lng = round(sum(p[0] for p in pts) / len(pts), 6)
            lat = round(sum(p[1] for p in pts) / len(pts), 6)
            if is_duplicate(dcode, lb, lng, lat):
                continue
            extras.append({
                "code": f"LB:{dcode}:{re.sub(r'[^A-Za-z0-9]+', '_', lb).strip('_')}",
                "name": lb,
                "n": 0,
                "d": dcode,
                "lng": lng,
                "lat": lat,
                "t": tl,
                "district": dname,
                "source": "lgd",
            })
            seen_pts[(dcode, phonetic_key(lb))].append((lng, lat, norm_key(lb)))

    out_path = os.path.join(DATA, "places_extra.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(extras, f, ensure_ascii=False, separators=(",", ":"))
    lgd_n = sum(1 for x in extras if x["source"] == "lgd")
    osm_n = sum(1 for x in extras if x["source"] == "osm")
    print(f"Wrote {len(extras)} extra TN places (lgd={lgd_n}, osm={osm_n}) to {out_path} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
