"""One-time seed script to populate Tamil Nadu railway stations, railway tracks, and 41 Chennai Metro stations.

Usage:
    python seed_railway_data.py
"""
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from railway_db import DB_PATH, init_db

HERE = os.path.dirname(os.path.abspath(__file__))
METRO_SHP = os.path.join(HERE, "data", "metro", "Chennai_Metro_Rail_Station.shp")
METRO_DBF = os.path.join(HERE, "data", "metro", "Chennai_Metro_Rail_Station.dbf")

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# Tamil Nadu split into 3 latitude bands so Overpass queries finish quickly without 502/504 timeouts
TN_BBOXES = [
    "8.0,76.2,10.0,80.4",
    "10.0,76.2,11.8,80.4",
    "11.8,76.2,13.6,80.4",
]

# 41 Chennai Metro stations (Blue Line: 26 + Green Line unique: 15)
CHENNAI_METRO_STATIONS = [
    # Blue Line
    ("Wimco Nagar Depot", 13.1846, 80.3075),
    ("Wimco Nagar", 13.1786, 80.3055),
    ("Thiruvottriyur", 13.1684, 80.3025),
    ("Thiruvottriyur Theradi", 13.1599, 80.3005),
    ("Kaladipet", 13.1511, 80.2981),
    ("Tollgate", 13.1426, 80.2952),
    ("New Washermenpet", 13.1333, 80.2921),
    ("Tondiarpet", 13.1243, 80.2892),
    ("Sir Theagaraya College", 13.1157, 80.2862),
    ("Washermanpet", 13.1082, 80.2818),
    ("Mannadi", 13.0958, 80.2856),
    ("High Court", 13.0875, 80.2853),
    ("Puratchi Thalaivar Dr. M.G. Ramachandran Central", 13.0815, 80.2731),
    ("Government Estate", 13.0695, 80.2721),
    ("LIC", 13.0644, 80.2660),
    ("Thousand Lights", 13.0581, 80.2581),
    ("AG-DMS", 13.0445, 80.2481),
    ("Teynampet", 13.0376, 80.2446),
    ("Nandanam", 13.0315, 80.2400),
    ("Saidapet", 13.0235, 80.2282),
    ("Little Mount", 13.0149, 80.2238),
    ("Guindy", 13.0091, 80.2132),
    ("Alandur", 13.0044, 80.2015),
    ("Nanganallur Road", 13.0002, 80.1941),
    ("Meenambakkam", 12.9877, 80.1765),
    ("Chennai International Airport", 12.9808, 80.1636),
    # Green Line (unique stations excluding Central & Alandur)
    ("Egmore", 13.0790, 80.2610),
    ("Nehru Park", 13.0785, 80.2500),
    ("Kilpauk", 13.0775, 80.2428),
    ("Pachaiyappa's College", 13.0757, 80.2323),
    ("Shenoy Nagar", 13.0788, 80.2252),
    ("Anna Nagar East", 13.0850, 80.2187),
    ("Anna Nagar Tower", 13.0850, 80.2087),
    ("Thirumangalam", 13.0852, 80.2000),
    ("Koyambedu", 13.0732, 80.1916),
    ("Puratchi Thalaivi Dr. J. Jayalalithaa CMBT", 13.0686, 80.2039),
    ("Arumbakkam", 13.0622, 80.2116),
    ("Vadapalani", 13.0508, 80.2121),
    ("Ashok Nagar", 13.0355, 80.2113),
    ("Ekkattuthangal", 13.0172, 80.2053),
    ("St. Thomas Mount", 12.9949, 80.1984),
]


def _overpass_query(query: str) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for attempt in range(1, 4):
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                req = urllib.request.Request(
                    endpoint,
                    data=data,
                    headers={"User-Agent": "PlotChoice-RailwaySeeder/1.0"},
                )
                with urllib.request.urlopen(req, timeout=120) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                print(f"[warn] attempt {attempt} {endpoint} failed: {e}", file=sys.stderr)
                last_err = e
        time.sleep(5 * attempt)
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def fetch_stations() -> list[tuple[str, str, str, float, float]]:
    """Fetch Tamil Nadu railway stations from Overpass API across 3 latitude bands."""
    seen: set[tuple[str, float, float]] = set()
    stations: list[tuple[str, str, str, float, float]] = []
    for idx, bbox in enumerate(TN_BBOXES, 1):
        query = f"""
        [out:json][timeout:60];
        node["railway"~"^(station|halt)$"]["station"!="subway"]({bbox});
        out body;
        """
        print(f"Fetching Tamil Nadu railway stations (band {idx}/{len(TN_BBOXES)})...")
        res = _overpass_query(query)
        for el in res.get("elements", []):
            tags = el.get("tags") or {}
            if tags.get("station") == "subway" or tags.get("subway") == "yes":
                continue
            name = (tags.get("name") or tags.get("name:en") or "").strip()
            if not name:
                continue
            lat = el.get("lat") if el.get("type") == "node" else (el.get("center") or {}).get("lat")
            lng = el.get("lon") if el.get("type") == "node" else (el.get("center") or {}).get("lon")
            if lat is None or lng is None:
                continue
            lat_f, lng_f = float(lat), float(lng)
            key = (name.lower(), round(lat_f, 3), round(lng_f, 3))
            if key in seen:
                continue
            seen.add(key)
            district = (tags.get("addr:district") or tags.get("is_in:district") or "").strip()
            stations.append((name, "railway", district, lat_f, lng_f))
    return stations


def fetch_tracks() -> list[tuple[str, str]]:
    """Fetch Tamil Nadu railway tracks from Overpass API across 3 latitude bands."""
    seen_ids: set[int] = set()
    tracks: list[tuple[str, str]] = []
    for idx, bbox in enumerate(TN_BBOXES, 1):
        query = f"""
        [out:json][timeout:90];
        way["railway"="rail"]({bbox});
        out geom;
        """
        print(f"Fetching Tamil Nadu railway tracks (band {idx}/{len(TN_BBOXES)})...")
        res = _overpass_query(query)
        for el in res.get("elements", []):
            if el.get("type") != "way":
                continue
            eid = el.get("id")
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            geom = el.get("geometry") or []
            if len(geom) < 2:
                continue
            coords = [[pt["lon"], pt["lat"]] for pt in geom if "lon" in pt and "lat" in pt]
            if len(coords) < 2:
                continue
            tags = el.get("tags") or {}
            name = (tags.get("name") or tags.get("ref") or "").strip()
            geojson = json.dumps({"type": "LineString", "coordinates": coords}, separators=(",", ":"))
            tracks.append((name, geojson))
    return tracks


def load_metro_from_shapefile() -> list[tuple[str, str, str, float, float]]:
    """Read Chennai Metro station names and centroids from the uploaded shapefile dataset."""
    if not (os.path.exists(METRO_SHP) and os.path.exists(METRO_DBF)):
        return [(name, "metro", "Chennai", lat, lng) for name, lat, lng in CHENNAI_METRO_STATIONS]

    with open(METRO_DBF, "rb") as dbf, open(METRO_SHP, "rb") as shp:
        num_rec, hdr_len, rec_len = struct.unpack("<IHH", dbf.read(32)[4:12])
        fields = []
        while True:
            b = dbf.read(32)
            if not b or b[0] == 0x0D:
                break
            fname = b[:11].split(b"\x00")[0].decode("utf-8", "replace")
            flen = b[16]
            fields.append((fname, flen))

        dbf.seek(hdr_len)
        shp.seek(100)  # skip 100-byte shapefile header
        rows: list[tuple[str, str, str, float, float]] = []
        for _ in range(num_rec):
            rec = dbf.read(rec_len)
            shp_hdr = shp.read(8)
            if len(rec) < rec_len or len(shp_hdr) < 8:
                break
            _rec_num, content_len_words = struct.unpack(">II", shp_hdr)
            content = shp.read(content_len_words * 2)

            pos = 1
            attrs = {}
            for fname, flen in fields:
                attrs[fname] = rec[pos : pos + flen].decode("utf-8", "replace").strip()
                pos += flen

            if rec[0] == 0x2A or len(content) < 36:  # deleted or null shape
                continue
            shape_type = struct.unpack("<i", content[:4])[0]
            if shape_type == 1:  # Point
                lng, lat = struct.unpack("<dd", content[4:20])
            elif shape_type in (5, 15, 25):  # Polygon / PolygonZ / PolygonM bbox center
                xmin, ymin, xmax, ymax = struct.unpack("<dddd", content[4:36])
                lng = (xmin + xmax) / 2.0
                lat = (ymin + ymax) / 2.0
            else:
                continue

            name = (attrs.get("station_na") or attrs.get("name") or "").strip()
            if not name:
                continue
            rows.append((name.title(), "metro", "Chennai", lat, lng))
    return rows


def main() -> None:
    stations = fetch_stations()
    tracks = fetch_tracks()
    metro_rows = load_metro_from_shapefile()

    conn = init_db(DB_PATH)
    try:
        conn.execute("DELETE FROM railway_stations")
        conn.execute("DELETE FROM railway_tracks")
        conn.executemany(
            "INSERT INTO railway_stations (name, type, district, lat, lng) VALUES (?, ?, ?, ?, ?)",
            stations + metro_rows,
        )
        conn.executemany(
            "INSERT INTO railway_tracks (name, geojson) VALUES (?, ?)",
            tracks,
        )
        conn.commit()
    finally:
        conn.close()

    print(
        f"Seeded {DB_PATH}: "
        f"{len(stations)} railway stations, "
        f"{len(metro_rows)} Chennai Metro stations, "
        f"{len(tracks)} railway track segments."
    )


if __name__ == "__main__":
    main()
