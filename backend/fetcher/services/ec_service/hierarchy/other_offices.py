"""Other registration offices whose village list has the same village: where the rest of its EC may be.

When an office is split or a village moves to a new office, the old office keeps the village on its list, because
the deeds registered there before the change stay in its EC. So the village appears on two lists. A common name
(Agaram) also appears on unrelated lists, so an office counts only when the two lists share several villages: the
old and the new office of the same area do (Padappai shares 10 of its 17 villages with Tambaram Joint 1), offices
that only share common names do not."""
from collections import defaultdict

from .build_village_index import _build_village_index

MIN_SHARED = 3          # villages the two offices' lists must have in common
MIN_SHARE = 0.15        # ... as a share of the shorter list
LIMIT = 3

_sets_for: tuple[int, dict] | None = None


def _office_sets(index: list[dict]) -> dict:
    """{(zone, district, sro) codes: {village key: index row}}, rebuilt when the index is rebuilt."""
    global _sets_for
    if _sets_for is None or _sets_for[0] != id(index):
        sets: dict = defaultdict(dict)
        for row in index:
            if row["_key"]:
                sets[(row["zone_code"], row["district_code"], row["sro_code"])].setdefault(row["_key"], row)
        _sets_for = (id(index), dict(sets))
    return _sets_for[1]


def _public(row: dict, shared: int) -> dict:
    return {"zone_code": row["zone_code"], "zone": row["zone"], "district_code": row["district_code"],
            "district": row["district"], "sro_code": row["sro_code"], "sro": row["sro"],
            "village_code": row["village_code"], "village": row["village"],
            "closed": row["sro_code"].endswith(":0") or "closed" in row["sro"].lower(), "shared_villages": shared}


def other_offices(zone_code: str, district_code: str, sro_code: str, village_code: str = "", village: str = "") -> dict:
    """The offices, best first, that list this office's village and share enough of its village list."""
    sets = _office_sets(_build_village_index())
    here = (zone_code, district_code, sro_code)
    mine = sets.get(here, {})
    row = next((r for r in mine.values() if village_code and r["village_code"] == village_code), None)
    key = row["_key"] if row else next((k for k, r in mine.items() if r["village"].strip().lower() == village.strip().lower()), "")
    found = []
    if key:
        for office, villages in sets.items():
            if office == here or key not in villages:
                continue
            shared = len(mine.keys() & villages.keys())
            if shared >= MIN_SHARED and shared / min(len(mine), len(villages)) >= MIN_SHARE:
                found.append((shared, villages[key]))
    found.sort(key=lambda x: -x[0])
    return {"village": row["village"] if row else village, "listed": bool(key),
            "offices": [_public(r, n) for n, r in found[:LIMIT]]}
