from difflib import SequenceMatcher

from core.errors import FetchError
from services.tamil import has_tamil

from .build_village_index import _build_village_index, _indexed_village_count
from .name_key import _ae_key, _name_key, _phonetic_key
from .tamil_key import _tamil_key


_EXTRA_REG_DISTRICTS = {
    "ariyal": ("arialu", "trichi"),
    "chengal": ("chengal", "tambar", "kanchip"),
    "chenai": ("chenai", "chengal", "tiruval", "tambar"),
    "coimba": ("coimba", "tirupur"),
    "cudalo": ("cudalo", "chidam", "virutac"),
    "darmap": ("darmap", "krisnag"),
    "dindig": ("dindug", "palani"),
    "erode": ("erode", "gobichet", "tirupur"),
    "kalaku": ("kalaku", "vilupur", "cudalo", "tindiv"),
    "kanchi": ("kanchip", "chengal", "tambar", "cheiar"),
    "kaniak": ("kaniak", "martand"),
    "karur": ("karur", "trici", "trichi", "palani"),
    "krisna": ("krisnag", "darmap"),
    "madura": ("madura", "periak"),
    "maialad": ("maiala", "nagapat", "kumbak"),
    "mailad": ("maiala", "nagapat", "kumbak"),
    "nagapa": ("nagapat", "maiala", "tiruvar"),
    "namaka": ("namaka", "salem"),
    "peramb": ("peramb", "arialu", "trichi"),
    "puduko": ("puduko", "karaik"),
    "ramana": ("ramana", "karaik", "sivagen"),
    "ranipe": ("ranipe", "velore", "kanchip", "cheiar"),
    "sivaga": ("sivagen", "karaik"),
    "tenkas": ("tenkas", "tirunel", "cheranm", "palaian"),
    "tanjav": ("tanjav", "kumbak", "patukot", "tiruvar"),
    "thanja": ("tanjav", "kumbak", "patukot", "tiruvar"),
    "tenil": ("uti", "coimba"),
    "nilgir": ("uti", "coimba"),
    "teni": ("periak", "madura"),
    "theni": ("periak", "madura"),
    "tiruch": ("trichi", "arialu"),
    "tirune": ("tirunel", "cheranm", "palaian", "tenkas"),
    "tirupa": ("tirupat", "tirupur", "velore"),
    "tirupu": ("tirupur", "palani", "erode", "coimba"),
    "tiruvana": ("tiruvana", "cheiar"),
    "tiruva": ("tiruval", "tiruvar", "chenai", "kanchip", "nagapat", "tanjav"),
    "totuku": ("tutico", "palaian", "tirunel"),
    "tutico": ("tutico", "palaian", "tirunel"),
    "velore": ("velore", "ranipe", "tirupat"),
    "vilupu": ("vilupu", "tindiv", "kalaku"),
    "virudu": ("virudu", "madura", "sivagen"),
}


def _in_hint_district(hint: str, dkey: str) -> bool:
    if not hint:
        return False
    if dkey.startswith(hint[:6]) or hint.startswith(dkey[:6]):
        return True
    for h_pref, reg_prefs in _EXTRA_REG_DISTRICTS.items():
        if hint.startswith(h_pref) and any(dkey.startswith(rp) for rp in reg_prefs):
            return True
    return False


_PUBLIC_KEYS = ("zone_code", "zone", "district_code", "district", "sro_code", "sro", "village_code", "village")


def find_village(name: str, district_hint: str = "", limit: int = 8) -> dict:
    """Cached villages whose name sounds like `name`, best first, with zone / district / SRO codes."""
    tamil = has_tamil(name)
    keyf, field, dfield = (_tamil_key, "_tkey", "_dtkey") if tamil else (_name_key, "_key", "_dkey")
    key = keyf(name)
    if len(key) < 3:
        raise FetchError("name must have at least 3 letters", 400)
    pkey = "" if tamil else _phonetic_key(name)
    aekey = "" if tamil else _ae_key(name)
    hint = keyf(district_hint)
    raw_q = name.strip().lower()
    min_len = int(len(key) * 0.6)
    max_len = int(len(key) / 0.6) + 1
    sm = SequenceMatcher(None, key, "")
    psm = SequenceMatcher(None, pkey, "")
    raw_sm = SequenceMatcher(None, raw_q, "")
    district_cache: dict[str, bool] = {}
    scored = []
    for row in _build_village_index():
        cand = row[field]
        clen = len(cand)
        if clen < min_len or clen > max_len:
            continue
        if cand == key:
            score = 1.0
        elif not tamil and pkey and row.get("_pkey") == pkey:
            score = 0.99
        elif not tamil and aekey and len(pkey) >= 5 and row.get("_aekey") == aekey:
            psm.set_seq2(row.get("_pkey") or "")
            if psm.ratio() < 0.72:
                continue
            score = 0.96
        else:
            sm.set_seq2(cand)
            if sm.quick_ratio() >= 0.75:
                score = sm.ratio()
            else:
                score = 0.0
            if score < 0.75 and not tamil and pkey:
                psm.set_seq2(row.get("_pkey") or "")
                if psm.quick_ratio() >= 0.80:
                    score = max(score, psm.ratio() * 0.96)
            if score < 0.75:
                continue
        dkey = row.get(dfield)
        if dkey is None:
            dkey = keyf(row["district"])
        in_district = district_cache.get(dkey)
        if in_district is None:
            in_district = district_cache[dkey] = _in_hint_district(hint, dkey)
        # Prevent cross-district fuzzy false positives (e.g. Nagore -> Nallore 0.833) when a district hint is given.
        if hint and not in_district and score < 0.98:
            continue
        raw_sm.set_seq2(row.get("_raw") or row["village"].lower())
        scored.append((score + (0.1 if in_district else 0) + 0.0005 * raw_sm.quick_ratio(), score, in_district, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    matches = [{**{k: r[k] for k in _PUBLIC_KEYS}, "score": round(sc, 3), "in_hint_district": ind}
               for _, sc, ind, r in scored[:limit]]
    return {"query": name, "district_hint": district_hint, "matches": matches,
            "indexed_villages": _indexed_village_count()}
