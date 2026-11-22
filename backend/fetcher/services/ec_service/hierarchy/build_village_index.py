# ---------------------------------------------------------------------------
# Village -> SRO lookup (cache only, never scrapes)
# A revenue village is often registered at an SRO that is NOT named after its
# taluk (e.g. Vilathuppatti, Illupur taluk -> Annavasal SRO). This searches the
# cached SRO village lists so a caller can pre-select zone/district/SRO/village.
# ---------------------------------------------------------------------------
import json
import os

from ..paths import VILLAGE_CACHE_DIR
from .get_hierarchy import get_hierarchy
from .name_key import _name_key
from .tamil_key import _tamil_key
from .village_cache_path import _village_cache_path

_village_index: list[dict] | None = None
_village_index_files = -1


def _indexed_village_count() -> int:
    """Number of villages in the (last built) index; the cache itself is only
    ever assigned in _build_village_index()."""
    return len(_village_index or [])


def _build_village_index() -> list[dict]:
    global _village_index, _village_index_files
    files = os.listdir(VILLAGE_CACHE_DIR) if os.path.isdir(VILLAGE_CACHE_DIR) else []
    if _village_index is not None and len(files) == _village_index_files:
        return _village_index
    index = []
    for zone_code, zone in get_hierarchy().items():
        for district_code, district in zone.get("districts", {}).items():
            for sro_code, sro in district.get("sros", {}).items():
                path = _village_cache_path(zone_code, district_code, sro_code)
                if not os.path.exists(path):
                    continue
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        villages = json.load(f)
                except (OSError, ValueError):
                    continue
                for v in villages:
                    index.append({
                        "zone_code": zone_code, "zone": zone.get("label", ""),
                        "district_code": district_code, "district": district.get("label", ""),
                        "sro_code": sro_code, "sro": sro.get("label", ""),
                        "village_code": v.get("value", ""), "village": v.get("label", ""),
                        "_key": _name_key(v.get("label", "")),
                        "_tkey": _tamil_key(v.get("label", "")),
                    })
    _village_index, _village_index_files = index, len(files)
    return index
