"""SQLite-backed railway & Chennai Metro connectivity lookup with Haversine distance and 24-hour cache."""
import json
import math
import os
import sqlite3
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "data", "railway.db")

EARTH_RADIUS_KM = 6371.0088
CACHE_TTL_SECONDS = 24 * 60 * 60
CACHE_MAX = 5000
MAX_STATION_KM = 10.0
TRACK_WARNING_KM = 0.5  # 500 metres

# Approximate bounding box for Chennai district (used as fallback if district param is omitted)
CHENNAI_BBOX = (12.88, 80.14, 13.24, 80.34)  # (min_lat, min_lng, max_lat, max_lng)

_LOCK = threading.Lock()
_CACHE: dict[tuple[float, float, str], tuple[float, dict]] = {}
_LOADED = False
_RAILWAY_STATIONS: list[tuple[str, str, float, float]] = []  # (name, district, lat, lng)
_METRO_STATIONS: list[tuple[str, str, float, float]] = []    # (name, district, lat, lng)
_TRACKS: list[tuple[str, list[list[tuple[float, float]]]]] = []  # (name, [polyline[(lat, lng), ...]])


class DataMissing(LookupError):
    """The lookup's database is not built on this machine (answered as HTTP 503)."""


def remember(cache: dict, key, now: float, result: dict) -> None:
    """Store a cached answer; start over when the cache is full so memory stays bounded."""
    if len(cache) >= CACHE_MAX:
        cache.clear()
    cache[key] = (now, result)


def init_db(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Create the railway_stations and railway_tracks tables if they do not exist."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS railway_stations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK (type IN ('railway', 'metro')),
            district TEXT NOT NULL DEFAULT '',
            lat REAL NOT NULL,
            lng REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS railway_tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT '',
            geojson TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_railway_stations_type ON railway_stations(type)")
    conn.commit()
    return conn


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _point_to_segment_km(
    plat: float, plng: float, alat: float, alng: float, blat: float, blng: float
) -> float:
    """Approximate shortest Haversine distance from point P to segment AB using local equirectangular projection."""
    if alat == blat and alng == blng:
        return haversine_km(plat, plng, alat, alng)
    cos_lat = math.cos(math.radians(plat))
    ax, ay = alng * cos_lat, alat
    bx, by = blng * cos_lat, blat
    px, py = plng * cos_lat, plat
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom == 0.0:
        return haversine_km(plat, plng, alat, alng)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    clat = alat + t * (blat - alat)
    clng = alng + t * (blng - alng)
    return haversine_km(plat, plng, clat, clng)


def _extract_polylines(geojson_str: str) -> list[list[tuple[float, float]]]:
    """Parse a LineString or MultiLineString GeoJSON geometry into (lat, lng) polylines."""
    try:
        geom = json.loads(geojson_str)
    except (ValueError, TypeError):
        return []
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    lines: list[list[tuple[float, float]]] = []
    if gtype == "LineString" and len(coords) >= 2:
        lines.append([(pt[1], pt[0]) for pt in coords if len(pt) >= 2])
    elif gtype == "MultiLineString":
        for line in coords:
            if len(line) >= 2:
                lines.append([(pt[1], pt[0]) for pt in line if len(pt) >= 2])
    return [line for line in lines if len(line) >= 2]


def _load_data(force: bool = False) -> None:
    """Load railway stations and tracks from SQLite into memory once."""
    global _LOADED, _RAILWAY_STATIONS, _METRO_STATIONS, _TRACKS
    if _LOADED and not force:
        return
    with _LOCK:
        if _LOADED and not force:
            return
        if not os.path.exists(DB_PATH):
            _RAILWAY_STATIONS = []
            _METRO_STATIONS = []
            _TRACKS = []
            _LOADED = True
            return
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.execute("SELECT name, type, district, lat, lng FROM railway_stations")
            rail: list[tuple[str, str, float, float]] = []
            metro: list[tuple[str, str, float, float]] = []
            for name, stype, district, lat, lng in cur.fetchall():
                if stype == "metro":
                    metro.append((name, district or "", float(lat), float(lng)))
                else:
                    rail.append((name, district or "", float(lat), float(lng)))

            tracks: list[tuple[str, list[list[tuple[float, float]]]]] = []
            cur = conn.execute("SELECT name, geojson FROM railway_tracks")
            for name, geojson_str in cur.fetchall():
                lines = _extract_polylines(geojson_str)
                if lines:
                    tracks.append((name or "", lines))
            _RAILWAY_STATIONS = rail
            _METRO_STATIONS = metro
            _TRACKS = tracks
            _LOADED = True
        finally:
            conn.close()


def _is_chennai(lat: float, lng: float, district: str) -> bool:
    if district:
        return district.strip().lower() == "chennai"
    min_lat, min_lng, max_lat, max_lng = CHENNAI_BBOX
    return min_lat <= lat <= max_lat and min_lng <= lng <= max_lng


def _nearest_station(
    lat: float, lng: float, stations: list[tuple[str, str, float, float]], max_km: float | None = None
) -> dict | None:
    best_name = None
    best_km = float("inf")
    for name, _dist, slat, slng in stations:
        # Fast bounding-box prefilter (~0.15 deg is ~16 km)
        if max_km is not None and (abs(lat - slat) > 0.2 or abs(lng - slng) > 0.2):
            continue
        d = haversine_km(lat, lng, slat, slng)
        if d < best_km:
            best_km = d
            best_name = name
    if best_name is None or (max_km is not None and best_km > max_km):
        return None
    return {"name": best_name, "distance_km": round(best_km, 2)}


def _nearest_track(lat: float, lng: float) -> dict | None:
    if not _TRACKS:
        return None
    best_km = float("inf")
    for _name, lines in _TRACKS:
        for line in lines:
            for i in range(len(line) - 1):
                alat, alng = line[i]
                blat, blng = line[i + 1]
                # Quick bounding check (~15 km)
                if max(alat, blat) < lat - 0.15 or min(alat, blat) > lat + 0.15:
                    continue
                if max(alng, blng) < lng - 0.15 or min(alng, blng) > lng + 0.15:
                    continue
                d = _point_to_segment_km(lat, lng, alat, alng, blat, blng)
                if d < best_km:
                    best_km = d
    # Fallback: if no track within ~15 km, scan all tracks so exact km is always returned
    if not math.isfinite(best_km):
        for _name, lines in _TRACKS:
            for line in lines:
                for i in range(len(line) - 1):
                    d = _point_to_segment_km(lat, lng, line[i][0], line[i][1], line[i + 1][0], line[i + 1][1])
                    if d < best_km:
                        best_km = d
    if not math.isfinite(best_km):
        return None
    return {
        "distance_km": round(best_km, 3),
        "is_too_close": best_km < TRACK_WARNING_KM,
    }


def nearby_railway(lat: float, lng: float, district: str = "") -> dict:
    """Return nearest railway station, nearest railway track, and Chennai Metro station (if in Chennai)."""
    _load_data()
    if not _RAILWAY_STATIONS and not _TRACKS:
        raise DataMissing("Railway data is not loaded on this server (run python seed_railway_data.py in backend/).")
    key = (round(lat, 5), round(lng, 5), district.strip().lower())
    now = time.time()
    with _LOCK:
        cached = _CACHE.get(key)
        if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
            return cached[1]

    station = _nearest_station(lat, lng, _RAILWAY_STATIONS, max_km=None)
    track = _nearest_track(lat, lng)
    metro = _nearest_station(lat, lng, _METRO_STATIONS, max_km=None) if _is_chennai(lat, lng, district) else None

    result = {
        "station": station,
        "track": track,
        "metro": metro,
        "in_chennai": _is_chennai(lat, lng, district),
    }

    with _LOCK:
        remember(_CACHE, key, now, result)
    return result


def stations_in_bbox(bbox: list[float], station_type: str | None = None) -> dict:
    """Return railway and/or metro stations inside bbox=[west, south, east, north] as a GeoJSON FeatureCollection."""
    _load_data()
    west, south, east, north = bbox
    features: list[dict] = []

    def _add(rows: list[tuple[str, str, float, float]], kind: str) -> None:
        for name, district, lat, lng in rows:
            if west <= lng <= east and south <= lat <= north:
                features.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [lng, lat]},
                        "properties": {"name": name, "type": kind, "district": district},
                    }
                )

    if station_type in (None, "", "railway"):
        _add(_RAILWAY_STATIONS, "railway")
    if station_type in (None, "", "metro"):
        _add(_METRO_STATIONS, "metro")

    return {"type": "FeatureCollection", "features": features}
