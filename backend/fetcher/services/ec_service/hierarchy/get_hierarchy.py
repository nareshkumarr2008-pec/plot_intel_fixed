import json

from ..paths import HIERARCHY_PATH

_hierarchy_cache: dict | None = None


def get_hierarchy() -> dict:
    global _hierarchy_cache
    if _hierarchy_cache is None:
        with open(HIERARCHY_PATH, "r", encoding="utf-8") as f:
            _hierarchy_cache = json.load(f)
    return _hierarchy_cache
