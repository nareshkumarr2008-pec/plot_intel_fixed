"""Build data/acquisition_notices.json: land acquisition notices in the Tamil Nadu Government Gazette.

  python tools/build_acquisition_notices.py                  # list the issues, download what is missing, read, write
  python tools/build_acquisition_notices.py --download-only  # only fetch the PDFs (safe to stop and run again)
  python tools/build_acquisition_notices.py --no-download    # read only the PDFs already downloaded
  python tools/build_acquisition_notices.py --data-dir D     # another data folder (default backend/data)

Source: the extraordinary gazettes of the Directorate of Stationery and Printing, stationeryprinting.tn.gov.in. Its
"Extraordinary Search" page lists every issue since 2008 with its subject and notification numbers. The issues whose
subject or notifications mention acquisition (about 1,450, ~1 GB) are downloaded once into data/_cache/gazette/ at
one request a second; their text is read with pypdf (every issue checked from 2010 on has a text layer).

Each notice names its Act and section, and its schedule names the place ("Kancheepuram District, Sriperumbudur Taluk,
Akkamapuram Village.") and lists the land row by row ("1. 882/11A2 Ryotwari / Dry 0.01.50 ..."). One record is
written per village schedule: the place, the survey numbers of its rows, the Act, section and kind of notice, its
purpose, notification number, date and the issue's link. When the rows cannot be read the record still names the
village, with rows_read false. Owner names, trees and structures in the schedules are not stored.

The gazette does not say when a notice was later withdrawn or lapsed, so a match is a lead to confirm with the
Collector's office, not proof that the land is still under acquisition.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
SITE = "https://www.stationeryprinting.tn.gov.in/"
INDEX_URL = SITE + "extra_search.php"
UA = {"User-Agent": "Mozilla/5.0 (compatible; PlotIntel-data-build/1.0; gazette index)"}
PAUSE_S = 1.0
OUT_NAME = "acquisition_notices.json"

# ---------------------------------------------------------------------------------------------------------------
# The list of issues


def index_rows(page: str) -> list[dict]:
    """The acquisition issues on the Extraordinary Search page: [{no, date (ISO), part, subject, href}], one per PDF."""
    out, seen = [], set()
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S | re.I):
        hrefs = re.findall(r'href="([^"]+\.pdf)"', row, re.I)
        if not hrefs or hrefs[0] in seen:
            continue
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        text = " ".join(cells)
        if not re.search(r"acqui", text, re.I):
            continue
        d = re.search(r"\b(\d{2})-(\d{2})-(\d{4})\b", text)
        part = next((c for c in cells if re.match(r"Part\s+[IVX]+", c)), "")
        subject = max(cells, key=len) if cells else ""
        seen.add(hrefs[0])
        out.append({"no": cells[0] if cells else "", "date": f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else "",
                    "part": part, "subject": subject[:300], "href": hrefs[0]})
    return out


def pdf_url(href: str) -> str:
    return SITE + urllib.parse.quote(href.replace("\\", "/").lstrip("/"), safe="/")


def cache_name(href: str) -> str:
    return re.sub(r"[^0-9A-Za-z._-]+", "_", href.replace("\\", "/"))


def _get(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def download(issues: list[dict], pdf_dir: str, missing_path: str) -> None:
    """Fetch each issue's PDF once; links that answer 404 are remembered and not asked again."""
    os.makedirs(pdf_dir, exist_ok=True)
    missing = set(json.load(open(missing_path))) if os.path.exists(missing_path) else set()
    todo = [x for x in issues if x["href"] not in missing and not os.path.exists(os.path.join(pdf_dir, cache_name(x["href"])))]
    print(f"{len(issues)} acquisition issues listed, {len(todo)} to download, {len(missing)} known missing")
    for k, x in enumerate(todo, 1):
        path = os.path.join(pdf_dir, cache_name(x["href"]))
        try:
            body = _get(pdf_url(x["href"]))
            if body[:5] != b"%PDF-":
                raise urllib.error.HTTPError(pdf_url(x["href"]), 404, "not a PDF", None, None)
            with open(path + ".part", "wb") as f:
                f.write(body)
            os.replace(path + ".part", path)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                missing.add(x["href"])
                json.dump(sorted(missing), open(missing_path, "w"))
            print(f"  {x['href']}: {e.code}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"  {x['href']}: {e}")
        if k % 50 == 0:
            print(f"  {k}/{len(todo)} downloaded")
        time.sleep(PAUSE_S)


def pdf_text(path: str) -> str:
    """The text of a PDF, cached next to it as .txt."""
    txt = path[:-4] + ".txt"
    if os.path.exists(txt):
        return open(txt, encoding="utf-8").read()
    from pypdf import PdfReader
    try:
        t = "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
    except Exception as e:                      # a damaged PDF: read nothing from it
        print(f"  {os.path.basename(path)}: unreadable ({e})")
        t = ""
    open(txt, "w", encoding="utf-8").write(t)
    return t


# ---------------------------------------------------------------------------------------------------------------
# Reading a notice

NAME = r"[A-Z][A-Za-z.()'-]*(?:[ ][A-Za-z.()'-]+){0,3}"
# "Kancheepuram District, Sriperumbudur Taluk, Akkamapuram Village." at the start of a line, the three parts on one
# line or split over two; a village may carry its number ("51.Kannikulam", "No. 90 Kannigaipair (Krishnapuram ...)").
HEAD = re.compile(
    rf"(?m)^[ \t]*(?:The\s+Schedule\s*)?(?P<d>{NAME})\s+District\s*,\s*(?P<t>{NAME})\s*,?\s*Taluk\s*,\s*"
    rf"(?:No\s*\.?\s*)?(?:\d{{1,4}}\s*[.,-]?\s*)?(?P<v>[A-Z][A-Za-z.()'&\s-]{{1,60}}?)\s*Village\b")
# the place a preamble gives when there is no schedule heading: "in Kilambakkam Village of Vandalur Taluk at
# Chengalpattu District", "in No.51.Kannikulam Village, Uthiramerur Taluk of Kancheepuram District",
# "of Vagurampatti Village, Namakkal Taluk, Namakkal District", "situated in Alandur Town, Alandur Taluk, ..."
PREAMBLE = re.compile(
    rf"\b(?:in|of)\s+(?:the\s+)?(?:No\s*\.?\s*)?(?:\d{{1,4}}\s*[.,-]?\s*)?"
    rf"(?P<v>[A-Z][A-Za-z.()'-]*(?:\s+[A-Z(&][A-Za-z.()'&-]*){{0,4}}?)\s+"
    rf"(?:Village|Town)\s*,?\s*(?:of\s+|in\s+)?(?P<t>{NAME})\s+Taluk\s*(?:,|of|at|in)\s*(?P<d>{NAME})\s+District")
SURVEY = r"\d{1,4}[A-Z]{0,2}(?:/[0-9A-Z]{1,6}){0,4}"
EXTENT = r"\d{1,3}\.\d{2,4}(?:\.\d{1,2})?"
CLASS = (r"(?:Ryotwari|Dry|Wet|Natham|Punjai|Nanjai|Poramboke|Government|Govt\.?|Manavari|Inam|Tank|Road|"
         r"Assessed|Unassessed|Grama|Pattadar)")
# a schedule row: serial number, survey number, then its extent, "Part" or the land class
# a row: serial, survey, and from about 2015 the sub-division made for the acquisition ("66/1B 66/1B2"), then the
# extent or the land class ("0.14.0 Dry", "00728 Natham", "R.Wet")
ROW = re.compile(rf"(?m)^[ \t]*\d{{1,4}}\s*\.?[ \t]+({SURVEY})(?:[ \t]+(\d{{1,4}}[A-Z]{{0,2}}(?:/[0-9A-Z]{{1,6}}){{1,4}}))?"
                 rf"(?:\s+Part)?\s+(?:{EXTENT}|(?:\d{{4,6}}\s+)?(?:R\.\s*)?{CLASS})", re.I)
# older schedules write "Ryotwari, wet, S.No. 39-1B2 (Part), ... bounded on the north by S.No. 39-2" (or "dry land,
# R.S.No.", "Ryotwari Dry S. No.", "Dry - S.No.", town surveys "Block-8, T.S.No. 22/2"): only the survey
# after the land class is acquired, the ones after "by" are its neighbours
SNO = re.compile(rf"(?:{CLASS}(?:\s+lands?)?|Block[\s.–-]*(?:No\.?\s*)?[0-9A-Z]{{1,4}})\s*[,–-]?\s*(?:[RT]\.\s*)?S\.\s*No\.?\s*(\d{{1,4}}[A-Z]{{0,2}}(?:[-/][0-9A-Z]{{1,6}}){{0,4}})\b", re.I)
ACTS = [
    (r"Right to Fair Compensation", "RFCTLARR Act 2013"),
    (r"Industrial\s+Purposes\s+Act", "TN Acquisition of Land for Industrial Purposes Act 1997"),
    (r"National\s+Highways\s+Act", "National Highways Act 1956"),
    (r"Highways\s+Act", "TN Highways Act 2001"),
    (r"Harijan\s+Welfare", "TN Acquisition of Land for Harijan Welfare Schemes Act 1978"),
    (r"Land\s+Acquisition\s+Act|Act\s+I\s+of\s+1894|\b1894\b", "Land Acquisition Act 1894"),
]
SECTION = re.compile(r"sub-?\s*section\s*\(?(\d+)\)?\s*of\s*section\s*\(?(\d+[A-Z]?)\)?|"
                     r"\bsection\s*\(?(\d+[A-Z]?)\)?\s*(?:\(\s*(\d+)\s*\))?", re.I)
NOTIFICATION = re.compile(r"\bNo\.\s*((?:VI|II)\s*\(\s*\d\s*\)\s*/\s*[0-9A-Za-z()./-]+)")
PURPOSE = re.compile(r"(?:to\s+wit|namely|viz\.?|purpose\s+to(?=\s*[“\"'])|needed\s+for(?!\s+(?:the\s+)?(?:above|said)))"
                     r"\s*[,:-]?\s*(?:for\s+)?(?:the\s+)?[“\"']?(.{8,220}?)"
                     r"(?=[”\"']|\.\s|\s+in\s+(?:the\s+)?(?:No\.?\s*)?(?:\d+\.?\s*)?[A-Z][a-z]+\s+Village|"
                     r",?\s+and\s+(?:it\s+)?having|\s+at\s+[A-Z][a-z]+\s+District|$)", re.I | re.S)
PERSON = re.compile(r"\b(?:son|wife|daughter|husband)\s+of\b|\b[SWD]\s*/\s*o\b", re.I)
FIX = [(r"/\s*\n\s*", "/"), (r"(\d)\s*/\s+(?=[0-9A-Z])", r"\1/"), (r"Distr\s+ict", "District"),
       (r"Tal\s+uk", "Taluk"), (r"Vil\s+lage", "Village")]


def _clean(t: str) -> str:
    for a, b in FIX:
        t = re.sub(a, b, t)
    return t


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip(" ,.;:-")


def act_of(window: str) -> str:
    hits = [(m.start(), label) for pat, label in ACTS for m in re.finditer(pat, window, re.I)]
    if not hits:
        return ""
    # the Act named last before the schedule; "National Highways" also matches "Highways Act": prefer the longer
    last = max(p for p, _ in hits)
    near = [label for p, label in hits if p >= last - 40]
    return near[0] if near else ""


def section_of(window: str, act: str) -> str:
    """The section the notice is made under, as "section 15(1)": the one cited next to the Act's name."""
    if not act:
        return ""
    best = ""
    for m in SECTION.finditer(window):
        s = f"section {m.group(2)}({m.group(1)})" if m.group(2) else f"section {m.group(3)}" + (
            f"({m.group(4)})" if m.group(4) else "")
        best = s                                                 # the last one before the schedule
        tail = window[m.end():m.end() + 160]
        if any(re.search(pat, tail, re.I) for pat, label in ACTS if label == act):
            return s                                             # cited right before the Act's name
    return best


def kind_of(window: str, act: str, section: str) -> str:
    w = window[-2500:]
    if re.search(r"\bERRATA\b|\bCorrigendum\b", w, re.I):
        return "errata"
    if re.search(r"withdraw|de-?notif|cancell?ation of (?:the )?(?:notification|notice)|section\s*48\b|section\s*93\b", w, re.I):
        return "withdrawal"
    if re.search(r"\bAmendment\b|\bamended\b", w, re.I):
        return "amendment"
    if re.search(r"\bDECLARATION\b", w) or (act == "RFCTLARR Act 2013" and section.startswith("section 19")) or (
            act == "Land Acquisition Act 1894" and section.startswith("section 6")):
        return "declaration"
    if act == "RFCTLARR Act 2013" and section.startswith("section 4"):
        return "social impact study"
    return "notice"


def purpose_of(window: str) -> str:
    """What the land is taken for, from the preamble: the first such phrase of the notice nearest the schedule."""
    hits = [_flat(m.group(1)) for m in PURPOSE.finditer(window[-4000:])]
    hits = [re.sub(r"^.*?\bto\s+wit\b[,:]?\s*", "", h, flags=re.I) for h in hits]
    hits = [re.sub(r"^(?:to|in|for|of)\s+(?:the\s+)?", "", h, flags=re.I) for h in hits]
    hits = [h.strip(" “”‘’\"'") for h in hits]
    hits = [h for h in hits if len(h) >= 8 and not re.match(r"(?:industrial|public|highways?)\s+purposes?$", h, re.I)
            and not PERSON.search(h)]          # a phrase that ran into the schedule's owner column: never kept
    return hits[0][:200] if hits else ""


def surveys_of(body: str) -> list[str]:
    seen = {}
    for s in [x for pair in ROW.findall(body) for x in pair] + SNO.findall(body):
        s = s.upper().replace("-", "/").strip("/")
        if s and s not in seen:
            seen[s] = None
    return list(seen)


def read_issue(text: str, issue: dict) -> list[dict]:
    """One record per village schedule in an issue's text."""
    t = _clean(text)
    heads = list(HEAD.finditer(t))
    out, info, start = [], {}, 0
    if not heads:
        for m in PREAMBLE.finditer(t):        # no schedule heading: the places the preambles name, without rows
            act = act_of(t[max(0, m.start() - 3000):m.end() + 600])
            out.append(_record(m, [], False, act, section_of(t[max(0, m.start() - 3000):m.end() + 600], act),
                               t[max(0, m.start() - 3000):m.end() + 600], issue))
        return _dedupe(out)
    for i, h in enumerate(heads):
        window = t[start:h.start()]
        act = act_of(window)
        if act:                                # a new notice before this schedule
            info = {"act": act, "section": section_of(window, act), "window": window}
        elif not info:                         # an issue that starts mid-notice: read what is before the schedule
            info = {"act": "", "section": "", "window": window}
        end = heads[i + 1].start() if i + 1 < len(heads) else min(len(t), h.end() + 60000)
        body = t[h.end():end]
        rows = surveys_of(body)
        out.append(_record(h, rows, bool(rows), info["act"], info["section"], info["window"], issue))
        start = h.end()
    return _dedupe(out)


def _record(m, rows, read, act, section, window, issue) -> dict:
    nos = NOTIFICATION.findall(window)
    return {
        "d": _flat(m.group("d")), "t": _flat(m.group("t")), "v": _flat(m.group("v")),
        "s": rows, "rows_read": read,
        "act": act, "sec": section, "kind": kind_of(window, act, section), "purpose": purpose_of(window),
        "no": re.sub(r"\s+", "", nos[-1]).rstrip(".") if nos else "",
        "date": issue.get("date", ""), "issue": issue.get("no", ""), "part": issue.get("part", ""),
        "url": pdf_url(issue["href"]) if issue.get("href") else "",
    }


def _dedupe(recs: list[dict]) -> list[dict]:
    """A notice printed twice in one issue (the schedule repeated after errata) is kept once, its rows merged."""
    by, out = {}, []
    for r in recs:
        k = (r["d"].lower(), r["t"].lower(), r["v"].lower(), r["act"], r["sec"], r["kind"], r["no"])
        if k in by:
            have = by[k]
            have["s"] += [s for s in r["s"] if s not in have["s"]]
            have["rows_read"] = have["rows_read"] or r["rows_read"]
        else:
            by[k] = r
            out.append(r)
    return out


# ---------------------------------------------------------------------------------------------------------------


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", default=DATA)
    ap.add_argument("--download-only", action="store_true")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--refresh-index", action="store_true", help="fetch the issue list again (it is cached a day)")
    a = ap.parse_args(argv)
    cache = os.path.join(a.data_dir, "_cache", "gazette")
    pdf_dir = os.path.join(cache, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    index_path = os.path.join(cache, "extra_search.html")
    fresh = os.path.exists(index_path) and time.time() - os.path.getmtime(index_path) < 86400
    if not a.no_download and (a.refresh_index or not fresh):
        print(f"Reading the issue list: {INDEX_URL}")
        open(index_path, "wb").write(_get(INDEX_URL, timeout=300))
    if not os.path.exists(index_path):
        sys.exit(f"No issue list: run without --no-download first ({INDEX_URL}).")
    issues = index_rows(open(index_path, encoding="utf-8", errors="replace").read())
    if not a.no_download:
        download(issues, pdf_dir, os.path.join(cache, "missing.json"))
    if a.download_only:
        return
    recs, read, empty = [], 0, 0
    for x in issues:
        path = os.path.join(pdf_dir, cache_name(x["href"]))
        if not os.path.exists(path):
            continue
        read += 1
        got = read_issue(pdf_text(path), x)
        empty += not got
        recs += got
    with_rows = sum(r["rows_read"] for r in recs)
    years = sorted({r["date"][:4] for r in recs if r["date"]})
    out = {
        "_schema": "notices: one per village schedule {d, t, v: district, taluk, village as printed; s: survey numbers "
                   "of its rows; rows_read; act; sec; kind: notice | declaration | social impact study | amendment | "
                   "errata | withdrawal; purpose; no: notification number; date; issue; part; url}",
        "built": datetime.date.today().isoformat(),
        "source": "Tamil Nadu Government Gazette, Extraordinary (stationeryprinting.tn.gov.in)",
        "years": [years[0], years[-1]] if years else [],
        "issues_listed": len(issues), "issues_read": read, "issues_without_a_place": empty,
        "notices": recs, "notices_with_rows": with_rows,
    }
    path = os.path.join(a.data_dir, OUT_NAME)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(issues)} issues listed, {read} read ({empty} with no place found) · {len(recs)} village notices, "
          f"{with_rows} with their survey numbers · {os.path.getsize(path) / 1e6:.1f} MB -> {path}")


if __name__ == "__main__":
    main()
