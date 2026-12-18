"""Land acquisition notices for a plot, from the Tamil Nadu Government Gazette (data/acquisition_notices.json, built by
tools/build_acquisition_notices.py).

A notice's schedule names a village and lists its survey numbers. A plot matches a notice when the notice is in the
plot's district and village (names compared with a spelling-tolerant key) and lists the plot's survey number, with a
sub-division that holds the plot's or is held by it. Notices of the village that do not list the survey, and notices
whose rows could not be read, are returned apart. The gazette does not say when a notice was withdrawn or lapsed, so a
match is a lead to confirm, not proof.
"""
import difflib
import json
import os
import re

from approvals import _district_key, _same_sub, key

FILE = "acquisition_notices.json"
BUILD = "tools/build_acquisition_notices.py"
MAX_VILLAGE = 8
MAX_UNREAD = 5
# the map's districts, and the gazette's other names for some of them
DISTRICTS = ["Ariyalur", "Chengalpattu", "Chennai", "Coimbatore", "Cuddalore", "Dharmapuri", "Dindigul", "Erode",
             "Kallakurichi", "Kanchipuram", "Kanniyakumari", "Karur", "Krishnagiri", "Madurai", "Mayiladuthurai",
             "Nagapattinam", "Namakkal", "Perambalur", "Pudukkottai", "Ramanathapuram", "Ranipet", "Salem", "Sivaganga",
             "Tenkasi", "Thanjavur", "The Nilgiris", "Theni", "Thiruvallur", "Thiruvarur", "Tiruchirappalli", "Tirunelveli",
             "Tirupathur", "Tiruppur", "Tiruvannamalai", "Tuticorin", "Vellore", "Villupuram", "Virudhunagar"]
ALIASES = {"Thoothukudi": "Tuticorin", "Trichy": "Tiruchirappalli", "Chengalpet": "Chengalpattu",
           "Kanyakumari": "Kanniyakumari", "Sivagangai": "Sivaganga", "Nilgiris": "The Nilgiris",
           "Dindugal": "Dindigul"}
_BY_KEY = {key(d): d for d in DISTRICTS} | {key(a): d for a, d in ALIASES.items()}


def district_name(printed: str) -> str:
    """The map's name for a district as the gazette prints it: 'Thoothukkudi' -> Tuticorin, 'Road at Tiruvallur' ->
    Thiruvallur, 'Triunelveli' -> Tirunelveli. A name close to none is returned as printed."""
    n = re.sub(r"\([^)]*\)", " ", printed or "")
    n = re.split(r"\b(?:at|in)\s+", n, flags=re.I)[-1]
    k = key(n)
    if k in _BY_KEY:
        return _BY_KEY[k]
    close = difflib.get_close_matches(k, list(_BY_KEY), n=1, cutoff=0.8)
    return _BY_KEY[close[0]] if close else n.strip()


def village_keys(name: str) -> set[str]:
    """Keys a village name can be known by: 'Thandurai (Pattabiram)' gives thandurai, pattabiram and the whole name;
    'Purasawalkam · village 199 (rev. 2/2/199)' (the map's Chennai names) gives purasawalkam."""
    n = re.split(r"\s+·\s+", name or "")[0]
    n = re.sub(r"^\s*(?:No\s*\.?\s*)?\d{1,4}\s*[.-]?\s*", "", n)
    n = re.sub(r"\(\s*(?:R|Rural|Urban|C\.?\s*T\.?|T\.?\s*P\.?|Town|(?:Block|Part)[\s.-]*[\w-]*)\s*\)", " ", n, flags=re.I)
    n = re.sub(r"\s+(?:Block|Part)[\s.-]*[IVX\d]+[A-Z]?\s*$", "", n, flags=re.I)      # "Kannigaipair Block-I"
    inside = re.findall(r"\(([^)]*)\)", n)
    bare = re.sub(r"\([^)]*\)", " ", n)
    both = re.split(r"\s+(?:and|&)\s+", bare)                    # "Kalapananayakapatti and Thuthikulam": either
    keys = {key(n), key(bare)} | {key(x) for x in inside + (both if len(both) > 1 else []) if len(key(x)) >= 4}
    return {k for k in keys if k}


def _survey(s: str) -> tuple[str, str]:
    base, _, sub = str(s or "").upper().partition("/")
    return base.strip(), sub.replace("/", "").strip()


def _brief(n: dict, match: str = "") -> dict:
    out = {k: n.get(k, "") for k in ("act", "sec", "kind", "purpose", "no", "date", "issue", "url")}
    out.update(village=n.get("v", ""), taluk=n.get("t", ""), surveys_listed=len(n.get("s") or []))
    if match:
        out["match"] = match
    return out


class AcquisitionNotices:
    def __init__(self, data_dir: str):
        self.notices, self.by_village, self.meta = [], {}, {}
        path = os.path.join(data_dir, FILE)
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.meta = {k: v for k, v in data.items() if k != "notices"}
        for n in data.get("notices", []):
            n["_d"] = set(_district_key(district_name(n.get("d", ""))))
            n["_s"] = [_survey(s) for s in n.get("s") or []]
            self.notices.append(n)
            for k in village_keys(n.get("v", "")):
                self.by_village.setdefault(k, []).append(n)

    def stats(self) -> str:
        if not self.notices:
            return f"not loaded (run {BUILD})"
        y = self.meta.get("years") or ["?", "?"]
        return f"{len(self.notices):,} village notices, {y[0]} to {y[1]}"

    def coverage(self) -> str:
        y = self.meta.get("years") or []
        span = f" from {y[0]} to {y[1]}" if y else ""
        return f"Tamil Nadu Government Gazette (Extraordinary) land acquisition notices{span}"

    def check(self, village: str, district: str, survey_no: str, subdiv: str = "") -> dict:
        if not self.notices:
            return {"status": "not_loaded", "build": BUILD}
        dk = set(_district_key(district_name(district or "")))
        seen, cands = set(), []
        for k in village_keys(village):
            for n in self.by_village.get(k, []):
                if id(n) not in seen and (not n["_d"] or n["_d"] & dk):
                    seen.add(id(n))
                    cands.append(n)
        sv, sd = str(survey_no or "").strip().upper(), str(subdiv or "").strip().upper()
        named, other, unread = [], [], []
        for n in cands:
            hit = next((b + (f"/{s}" if s else "") for b, s in n["_s"] if b == sv and _same_sub(s, sd)), "")
            if hit:
                named.append(_brief(n, hit))
            elif n.get("rows_read"):
                other.append(_brief(n))
            else:
                unread.append(_brief(n))
        newest = lambda x: x.get("date") or ""
        named.sort(key=newest, reverse=True)
        other.sort(key=newest, reverse=True)
        unread.sort(key=newest, reverse=True)
        # a withdrawal printed for the village after a notice naming the survey: the land may have been released
        last_named = max((x["date"] for x in named if x["kind"] != "withdrawal"), default="")
        released = any(x["kind"] == "withdrawal" and x["date"] >= last_named for x in named + other + unread) if named else False
        return {
            "status": "ok",
            "named": named,
            "village": other[:MAX_VILLAGE], "village_total": len(other),
            "unread": unread[:MAX_UNREAD], "unread_total": len(unread),
            "withdrawal_after": released,
            "source": self.coverage(),
            "years": self.meta.get("years") or [],
            "built": self.meta.get("built", ""),
        }
