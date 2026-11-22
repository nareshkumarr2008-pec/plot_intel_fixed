from core.errors import FetchError

from .build_village_index import _build_village_index, _indexed_village_count
from .name_key import _name_key
from .tamil_key import _tamil_key


def find_village(name: str, district_hint: str = "", limit: int = 8) -> dict:
    from difflib import SequenceMatcher
    from services.tamil import has_tamil
    tamil = has_tamil(name)                       # Tamil name (from a Tamil Patta) -> Tamil-aware keys
    keyf, field = (_tamil_key, "_tkey") if tamil else (_name_key, "_key")
    key = keyf(name)
    if len(key) < 3:
        raise FetchError("name must have at least 3 letters", 400)
    hint = keyf(district_hint)
    scored = []
    for row in _build_village_index():
        score = SequenceMatcher(None, key, row[field]).ratio()
        if score < 0.75:
            continue
        dkey = keyf(row["district"])
        in_district = bool(hint) and (dkey.startswith(hint[:6]) or hint.startswith(dkey[:6]))
        scored.append((score + (0.1 if in_district else 0), score, in_district, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    matches = [{**{k: v for k, v in r.items() if k != "_key"}, "score": round(sc, 3), "in_hint_district": ind}
               for _, sc, ind, r in scored[:limit]]
    for m in matches:
        m.pop("_tkey", None)
    return {"query": name, "district_hint": district_hint, "matches": matches,
            "indexed_villages": _indexed_village_count()}
