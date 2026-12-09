"""SQLite-backed Tamil Nadu bus stand & bus stop lookup with Haversine distance and 24-hour cache."""
import os
import sqlite3
import threading
import time

from railway_db import CACHE_TTL_SECONDS, DataMissing, haversine_km, remember

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "data", "bus.db")

_LOCK = threading.Lock()
_CACHE: dict[tuple[float, float], tuple[float, dict]] = {}
_LOADED = False
_BUS_STANDS: list[tuple[str, str, float, float]] = []  # (name, district, lat, lng)
_BUS_STOPS: list[tuple[str, str, float, float]] = []   # (name, district, lat, lng)


def init_db(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Create the bus_stops table if it does not exist."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS bus_stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK (type IN ('bus_stand', 'bus_stop')),
            district TEXT NOT NULL DEFAULT '',
            lat REAL NOT NULL,
            lng REAL NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bus_stops_type ON bus_stops(type)")
    conn.commit()
    return conn


def _load_data(force: bool = False) -> None:
    """Load bus stands and bus stops from SQLite into memory once."""
    global _LOADED, _BUS_STANDS, _BUS_STOPS
    if _LOADED and not force:
        return
    with _LOCK:
        if _LOADED and not force:
            return
        if not os.path.exists(DB_PATH):
            _BUS_STANDS = []
            _BUS_STOPS = []
            _LOADED = True
            return
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.execute("SELECT name, type, district, lat, lng FROM bus_stops")
            stands: list[tuple[str, str, float, float]] = []
            stops: list[tuple[str, str, float, float]] = []
            for name, stype, district, lat, lng in cur.fetchall():
                row = (name, district or "", float(lat), float(lng))
                if stype == "bus_stand":
                    stands.append(row)
                else:
                    stops.append(row)
            _BUS_STANDS = stands
            _BUS_STOPS = stops
            _LOADED = True
        finally:
            conn.close()


def _nearest(
    lat: float, lng: float, rows: list[tuple[str, str, float, float]]
) -> dict | None:
    best_name = None
    best_km = float("inf")
    for name, _dist, slat, slng in rows:
        d = haversine_km(lat, lng, slat, slng)
        if d < best_km:
            best_km = d
            best_name = name
    if best_name is None:
        return None
    return {"name": best_name, "distance_km": round(best_km, 2)}


def nearby_bus(lat: float, lng: float) -> dict:
    """Return the nearest bus stand and the nearest bus stop."""
    _load_data()
    if not _BUS_STANDS and not _BUS_STOPS:
        raise DataMissing("Bus stop data is not loaded on this server (run python seed_bus_data.py in backend/).")
    key = (round(lat, 5), round(lng, 5))
    now = time.time()
    with _LOCK:
        cached = _CACHE.get(key)
        if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
            return cached[1]

    result = {
        "bus_stand": _nearest(lat, lng, _BUS_STANDS),
        "bus_stop": _nearest(lat, lng, _BUS_STOPS),
    }
    with _LOCK:
        remember(_CACHE, key, now, result)
    return result


def stops_in_bbox(bbox: list[float], stop_type: str | None = None, limit: int = 1500) -> dict:
    """Return bus stands and/or bus stops inside bbox=[west, south, east, north] as GeoJSON."""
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
                if len(features) >= limit:
                    return

    if stop_type in (None, "", "bus_stand"):
        _add(_BUS_STANDS, "bus_stand")
    if stop_type in (None, "", "bus_stop") and len(features) < limit:
        _add(_BUS_STOPS, "bus_stop")

    return {"type": "FeatureCollection", "features": features}
