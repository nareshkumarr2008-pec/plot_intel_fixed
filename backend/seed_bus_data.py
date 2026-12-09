"""Seed Tamil Nadu bus stands and bus stops from data/tn_bus_stands_stops.csv into bus.db.

Usage:
    python seed_bus_data.py
"""
import csv
import os

from bus_db import DB_PATH, init_db

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(HERE, "data", "tn_bus_stands_stops.csv")


def load_bus_from_csv() -> list[tuple[str, str, str, float, float]]:
    """Read Tamil Nadu bus stands (Main_Bus=Yes) and bus stops (Main_Bus=No) from tn_bus_stands_stops.csv."""
    rows: list[tuple[str, str, str, float, float]] = []
    seen: set[tuple[str, str, float, float]] = set()
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        for rec in csv.DictReader(f):
            name = (rec.get("Bus_Stop_Name") or rec.get("Bus Stand Name") or "").strip()
            if not name:
                continue
            main_bus = (rec.get("Main_Bus") or rec.get("Main Bus") or "").strip().lower()
            kind = "bus_stand" if main_bus == "yes" else "bus_stop"
            district = (rec.get("District") or "").strip()
            lat = float(rec["Latitude"])
            lng = float(rec["Longitude"])
            key = (kind, name.lower(), round(lat, 4), round(lng, 4))
            if key in seen:
                continue
            seen.add(key)
            rows.append((name, kind, district, lat, lng))
    return rows


def main() -> None:
    rows = load_bus_from_csv()
    conn = init_db(DB_PATH)
    try:
        conn.execute("DELETE FROM bus_stops")
        conn.executemany(
            "INSERT INTO bus_stops (name, type, district, lat, lng) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
    finally:
        conn.close()

    stands = sum(1 for r in rows if r[1] == "bus_stand")
    stops = sum(1 for r in rows if r[1] == "bus_stop")
    print(f"Seeded {DB_PATH}: {stands} bus stands, {stops} bus stops from {CSV_PATH}.")


if __name__ == "__main__":
    main()
