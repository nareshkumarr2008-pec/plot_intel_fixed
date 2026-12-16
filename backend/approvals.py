"""Layout and building approvals for a plot, from the TNRERA registers the document fetcher keeps.

Each TNRERA registration describes its land ("... comprised in S.Nos. 30/1A1A, 30/1B of Padappai Village, Kundrathur
Taluk, Kancheepuram District") and the approval behind it ("The Deputy Director, T&CP, Kancheepuram District approved
the layout No. 71/2026 ..."). From these two texts this module finds:
  - the registrations that name the plot's survey number in its village, and
  - the planning authority (DTCP's district office, CMDA, or a local planning authority) that approved the projects in
    the village, which is the authority a layout or building there goes to.

The records are read from the fetcher's data folder: the copy a refresh wrote (fetcher/data/rera_cmda_cache/
records.json) when there is one, else the snapshot kept in git (fetcher/data/rera_cmda_records.json). CMDA's own
approval lists carry permit numbers only, no survey or village, so they cannot be matched to a plot.
"""
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
# the fetcher's data folder: backend/fetcher/data in the repo, /srv/fetcher/data next to /srv/map in the image
DATA_DIRS = [os.path.join(HERE, "fetcher", "data"), os.path.join(HERE, "..", "fetcher", "data")]
MAX_PROJECTS = 5

# districts split since 2019 and their parents: a record may use either name
SPLITS = {"chengalpattu": "kancheepuram", "ranipet": "vellore", "tirupathur": "vellore",
          "kallakurichi": "villupuram", "tenkasi": "tirunelveli", "mayiladuthurai": "nagapattinam"}


def key(name):
    """A spelling-tolerant key: 'Kancheepuram' and 'Kanchipuram', 'Thiruvallur' and 'Tiruvallur' give the same."""
    s = re.sub(r"[^a-z]", "", (name or "").lower())
    for a, b in (("zh", "l"), ("th", "t"), ("dh", "d"), ("ch", "c"), ("sh", "s"), ("kh", "k"), ("ph", "p"),
                 ("bh", "b"), ("ee", "i"), ("oo", "u")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def _district_key(name):
    k = key(name)
    return key(SPLITS.get(re.sub(r"[^a-z]", "", name.lower()), "")) or k, k


# "S.No." "S.Nos." "S.F.No:" "Survey No." "Survery No." "Survey Number:" "R.S.No." (not T.S.No., a town survey number)
SURVEY_KEY = re.compile(r"(?<![TtWw]\.)(?<![Tt]\. )\b(?:S\.?\s*F\.?\s*No|R\.?\s*S\.?\s*No|S\.?\s*No|Surve?r?y\s*N(?:o|umber))s?\b[.:\s]*",
                        re.I)
LIST_END = re.compile(r"\bof\b|\bvillage\b|\bblock\b|\bward\b|\bT\.?\s*S\.?\s*No|;|\(Patta\)", re.I)
TOKEN = re.compile(r"^(\d+)\s*(?:/\s*([0-9A-Za-z/]+))?$")
SUB_ONLY = re.compile(r"^(?=[0-9A-Za-z/]*[A-Za-z])[0-9A-Za-z/]{1,10}$")


def surveys(text):
    """[(survey number, sub-division)] a description lists: '40/4A, 4B1, 41/1B' gives 40/4A, 40/4B1, 41/1B."""
    out = []
    for m in SURVEY_KEY.finditer(text or ""):
        rest = text[m.end():m.end() + 400]
        end = LIST_END.search(rest)
        seg = rest[:end.start()] if end else rest
        seg = re.sub(r"\((?:pt|part|document)\)|(?<=[0-9A-Za-z])\s*\bpt\b|(?<=\d)pt\b|\bpart\b", " ", seg, flags=re.I)
        base = None
        for tok in re.split(r",|&|\band\b", seg):
            tok = re.sub(r"\s*/\s*", "/", tok.strip(" .:-"))
            if not tok:
                continue
            t = TOKEN.match(tok)
            if t:
                base = t.group(1)
                out.append((base, (t.group(2) or "").upper()))
            elif base and SUB_ONLY.match(tok):
                out.append((base, tok.upper()))
            else:
                break                                  # words: the list has ended
    return out


VILLAGE = re.compile(r"\bof\s+([A-Za-z][A-Za-z.' ]{1,40}?)\s*(?:Village|Panchayat|Town|,)", re.I)
DISTRICT = re.compile(r"([A-Za-z]+)\s+District", re.I)


def villages(text):
    """Keys of the village names a description gives ('of Padappai Village' -> key('Padappai'))."""
    return {key(re.sub(r"\b(village|east|west|north|south)\b", "", v, flags=re.I)) or key(v)
            for v in VILLAGE.findall(text or "")} - {""}


def authority(text):
    """(authority, office) an approval text names: ('DTCP', 'Deputy Director, T&CP, Kancheepuram District'),
    ('CMDA', 'CMDA'), ('LPA', 'Coimbatore Local Planning Authority'), or None."""
    t = text or ""
    if re.search(r"\bCMDA\b|Chennai Metropolitan Development Authority", t, re.I):
        return "CMDA", "CMDA"
    m = re.search(r"((?:Deputy|Joint|Assistant)\s+Director)\s*,?\s*(?:of\s+)?T\s*&\s*C\s*P\s*,?\s*([A-Za-z ]+?)\s+"
                  r"(District|Region)", t, re.I)
    if m:
        return "DTCP", f"{m.group(1).title()}, T&CP, {m.group(2).strip().title()} {m.group(3).title()}"
    if re.search(r"\bT\s*&\s*C\s*P\b|\bDTCP\b|Town and Country Planning", t, re.I):
        return "DTCP", "DTCP"
    m = re.search(r"([A-Za-z]+\s+(?:Local Planning Authority|New Town Development Authority))", t, re.I)
    if m:
        return "LPA", m.group(1).strip().title()
    return None


def _same_sub(a, b):
    """One sub-division inside the other ('1A' holds '1A1A'), or either is the whole survey."""
    a, b = a.upper().replace("/", ""), b.upper().replace("/", "")
    return not a or not b or a.startswith(b) or b.startswith(a)


class Approvals:
    def __init__(self, data_dirs=DATA_DIRS):
        self.records, self.by_village, self.source, self.date = [], {}, "", ""
        for d in data_dirs:
            for path in (os.path.join(d, "rera_cmda_cache", "records.json"), os.path.join(d, "rera_cmda_records.json")):
                if os.path.exists(path):
                    self._load(path)
                    return

    def _load(self, path):
        with open(path, encoding="utf-8") as f:
            snap = json.load(f)
        self.date = (snap.get("generatedAt") or "")[:10]
        years = sorted({r.get("year") for r in snap.get("records", []) if r.get("authority") == "RERA" and r.get("year")})
        self.source = f"TNRERA registers of layouts and buildings{f' ({years[0]} to {years[-1]})' if years else ''}"
        for r in snap.get("records", []):
            if r.get("authority") != "RERA":
                continue
            text = r.get("details") or ""
            rec = {"r": r, "surveys": surveys(text), "auth": authority(r.get("approval")),
                   "districts": {k for d in DISTRICT.findall(text) for k in _district_key(d)}}
            self.records.append(rec)
            for v in villages(text):
                self.by_village.setdefault(v, []).append(rec)

    def stats(self):
        return f"{len(self.records):,} RERA registrations" if self.records else "not loaded (no RERA records)"

    def check(self, village, district, survey_no, subdiv=""):
        if not self.records:
            return {"status": "not_loaded"}
        dk = set(_district_key(district or ""))
        recs = [x for x in self.by_village.get(key(village), []) if not x["districts"] or x["districts"] & dk]
        sv = str(survey_no or "").strip()
        hits = [x for x in recs if any(n == sv and _same_sub(s, subdiv or "") for n, s in x["surveys"])]
        hits.sort(key=lambda x: x["r"].get("year") or "", reverse=True)
        offices = Counter(x["auth"] for x in recs if x["auth"])
        top = offices.most_common(1)[0] if offices else None
        bodies = Counter(a for a, _ in offices.elements())
        return {
            "status": "ok",
            "village_projects": len(recs),
            "projects": [{
                "number": x["r"].get("number", ""), "title": x["r"].get("title", ""), "kind": x["r"].get("kind", ""),
                "date": x["r"].get("date", ""), "approval": (x["r"].get("approval") or "")[:600],
                "surveys": [f"{n}/{s}" if s else n for n, s in x["surveys"] if n == sv][:6],
            } for x in hits[:MAX_PROJECTS]],
            "more_projects": max(0, len(hits) - MAX_PROJECTS),
            "authority": {"body": top[0][0], "office": top[0][1], "count": top[1], "of": len(recs),
                          "bodies": dict(bodies)} if top else None,
            "source": self.source,
            "dataset_date": self.date,
        }
