"""Official CMDA & TNRERA registry search, SQLite/JSON snapshot store, and live portal refresher."""
from __future__ import annotations

import hashlib
import http.cookiejar
import json
import os
import re
import sqlite3
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse

from bs4 import BeautifulSoup

from core.errors import FetchError

_FETCHER_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = _FETCHER_DIR / "data"
SNAPSHOT_PATH = DATA_DIR / "rera_cmda_records.json"     # the copy kept in git
DB_PATH = DATA_DIR / "rera_cmda_cache" / "registry.sqlite"
EXPORT_MAX = 2000


def live_path() -> Path:
    """Where a refresh writes its records: next to the cache database, outside git."""
    return DB_PATH.parent / "records.json"


def _current_path() -> Path:
    """The refreshed records when a refresh has run on this machine, else the copy kept in git."""
    live = live_path()
    return live if live.exists() else SNAPSHOT_PATH

HOSTS = {"www.cmdachennai.gov.in", "cmdachennai.gov.in", "rera.tn.gov.in"}
COVERAGE_TEXT = (
    "CMDA online approval lists for 2025 and 2026; TNRERA online building and layout registers for 2024, "
    "2025 and 2026. Older CMDA lists, offline RERA registrations, agents, complaints and regularisation lists "
    "are not included. Names and locations are searchable where published in the source table; CMDA tables "
    "require a file or permit number."
)

SOURCES = [
    {"id": "cmda-2026", "authority": "CMDA", "kind": "Planning permissions",
     "label": "CMDA online approvals · 2026",
     "url": "https://www.cmdachennai.gov.in/OnlinePPAApprovalDetails/2026.html"},
    {"id": "cmda-2025", "authority": "CMDA", "kind": "Planning permissions",
     "label": "CMDA online approvals · 2025",
     "url": "https://www.cmdachennai.gov.in/OnlinePPAApprovalDetails/2025.html"},
    {"id": "rera-online-building", "authority": "RERA", "kind": "Building",
     "label": "TNRERA online buildings · 2026",
     "url": "https://rera.tn.gov.in/registered-building/tn", "year": 2026},
    {"id": "rera-online-layout", "authority": "RERA", "kind": "Layout",
     "label": "TNRERA online layouts · 2026",
     "url": "https://rera.tn.gov.in/registered-layout/tn", "year": 2026},
]
for _kind in ("building", "layout"):
    for _year in (2025, 2024):
        SOURCES.append({
            "id": f"rera-online-{_kind}-{_year}",
            "authority": "RERA",
            "kind": _kind.title(),
            "label": f"TNRERA online {_kind}s · {_year}",
            "url": f"https://rera.tn.gov.in/registered-{_kind}/tn",
            "year": _year,
        })

_RERA_NUM_RE = re.compile(r"(?:TNRERA|TN)\s*/\s*\d+\s*/\s*[A-Za-z]+(?:\s*/\s*Offline)?\s*/\s*\d+\s*/\s*\d{4}", re.I)
_DATE_RE = re.compile(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})")
_NON_ALNUM_RE = re.compile(r"[\W_]+", re.U)

_snap_lock = threading.Lock()
_snap_cache: dict = {"mtime": None, "data": None}
_refresh_lock = threading.Lock()
_refresh_state: dict = {"running": False, "message": "Ready", "error": None}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _compact(value: str) -> str:
    return _NON_ALNUM_RE.sub("", str(value or "").lower())


def safe_url(base: str, href: str) -> str | None:
    url = urljoin(base, href)
    p = urlparse(url)
    return url if p.scheme in ("http", "https") and p.hostname in HOSTS else None


def _date_key(record: dict) -> int:
    m = _DATE_RE.search(record.get("date") or "")
    if not m:
        return 0
    return int(f"{m.group(3)}{m.group(2).zfill(2)}{m.group(1).zfill(2)}")


def parse(html: str, source: dict, fetched_at: str) -> list[dict]:
    """Parse one CMDA or TNRERA registry HTML table into normalized records."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    base_el = soup.find("base", href=True)
    base = (safe_url(source["url"], base_el["href"]) if base_el else None) or source["url"]
    records = []
    for row in soup.select("tr"):
        cells = row.find_all("td", recursive=False)
        if len(cells) < 8:
            continue
        text = [clean(c.get_text(" ", strip=True)) for c in cells]
        if source["authority"] == "CMDA":
            if not text[1].startswith("CMDA/"):
                continue
            number, permit, date, kind = text[1:5]
            title = f"{kind} · {permit}"
            promoter = details = approval = completion = ""
            status = "Listed in approval register"
            year = date[-4:]
        else:
            match = _RERA_NUM_RE.search(text[1])
            if not match:
                continue
            number = re.sub(r"\s+", "", match.group())
            dm = _DATE_RE.search(text[1])
            date = dm.group() if dm else ""
            permit = ""
            promoter, details, approval, completion = text[2:6]
            lines = [clean(x) for x in cells[3].get_text("\n", strip=True).splitlines() if clean(x)]
            if lines and re.match(r"Project\s*Name\s*:", lines[0], re.I):
                title = re.sub(r"^Project\s*Name\s*:\s*", "", lines[0], flags=re.I)
            else:
                title = "Project name not stated"
            kind, status, year = source["kind"], text[-1] or "Not stated", number[-4:]

        docs = []
        seen = set()
        for cell in cells:
            for link in cell.select("a[href]"):
                url = safe_url(base, link["href"])
                if url and url not in seen and not link["href"].startswith("#"):
                    seen.add(url)
                    label = clean(link.get_text(" ", strip=True)) or (
                        "Form C registration certificate" if "/formcqr/" in url else "Official document"
                    )
                    docs.append({"label": label, "url": url})

        rid = hashlib.sha256(f"{source['id']}|{number}|{permit}".encode()).hexdigest()[:20]
        records.append({
            "id": rid,
            "authority": source["authority"],
            "number": number,
            "permit": permit,
            "title": title,
            "kind": kind,
            "date": date,
            "year": year,
            "promoter": promoter,
            "details": details,
            "approval": approval,
            "completion": completion,
            "status": status,
            "documents": docs,
            "sourceId": source["id"],
            "sourceUrl": source["url"],
            "fetchedAt": fetched_at,
        })

    if not records:
        raise ValueError("No registry rows recognised. Source may have changed or returned a challenge; previous records retained.")
    unique = {r["id"]: r for r in records}
    return list(unique.values())


def download(source: dict) -> str:
    """Fetch official HTML over HTTPS (posting the year selector + _token when required)."""
    last = None
    for attempt in range(2):
        try:
            headers = {"User-Agent": "LandRecordCheck/1.0 (public registry research)", "Accept": "text/html"}
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            req = urllib.request.Request(source["url"], headers=headers)
            response = opener.open(req, timeout=90)
            if source.get("year"):
                landing = response.read(40_000_001).decode("utf-8", errors="replace")
                response.close()
                soup = BeautifulSoup(landing, "lxml")
                form = next((f for f in soup.find_all("form") if f.find("select", attrs={"name": "year"})), None)
                if not form or not form.find("option", attrs={"value": str(source["year"])}):
                    raise ValueError("Requested year is not available in the official year selector")
                token_el = form.find("input", attrs={"name": "_token"})
                if not token_el:
                    raise ValueError("Official year-filter form token is missing")
                action = safe_url(source["url"], form.get("action", source["url"]))
                if not action:
                    raise ValueError("Unexpected year-filter form destination")
                body = urlencode({"year": source["year"], "_token": token_el.get("value", "")}).encode()
                req = urllib.request.Request(action, data=body, headers=dict(headers, Referer=source["url"]))
                response = opener.open(req, timeout=90)
            with response:
                if urlparse(response.url).hostname not in HOSTS:
                    raise ValueError("Unexpected redirect outside official sources")
                data = response.read(40_000_001)
                if len(data) > 40_000_000:
                    raise ValueError("Source exceeds 40 MB size limit")
                return data.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        except Exception as exc:
            last = exc
            if attempt == 0:
                time.sleep(2)
    raise last


def refresh(cache_dir: str | Path | None = None, progress=None) -> dict:
    """Scrape official CMDA & TNRERA portals into SQLite and atomically replace the JSON snapshot."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, source_id TEXT NOT NULL, payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")

    if not db.execute("SELECT count(*) FROM records").fetchone()[0] and _current_path().exists():
        baseline = json.loads(_current_path().read_text(encoding="utf-8"))
        if baseline.get("schemaVersion") != 1:
            raise ValueError("Unsupported existing snapshot; refusing to overwrite")
        with db:
            db.executemany(
                "INSERT OR IGNORE INTO records VALUES(?,?,?)",
                [(r["id"], r["sourceId"], json.dumps(r, ensure_ascii=False)) for r in baseline["records"]],
            )
            db.executemany(
                "INSERT OR IGNORE INTO sources VALUES(?,?)",
                [(s["id"], json.dumps(s)) for s in baseline["sources"]],
            )

    outcomes = []
    for source in SOURCES:
        if progress:
            progress("Reading " + source["label"])
        fetched_at = _now()
        try:
            cached = Path(cache_dir) / f"{source['id']}.html" if cache_dir else None
            if cached and cached.exists():
                html = cached.read_text(encoding="utf-8")
                fetched_at = datetime.fromtimestamp(cached.stat().st_mtime, timezone.utc).isoformat()
            else:
                html = download(source)
            records = parse(html, source, fetched_at)
            if source.get("year") and any(r["year"] != str(source["year"]) for r in records):
                raise ValueError("Returned rows do not match the requested year; previous records retained")
            previous_count = db.execute("SELECT count(*) FROM records WHERE source_id=?", (source["id"],)).fetchone()[0]
            if previous_count and len(records) < previous_count * 0.75:
                raise ValueError("Record count dropped by more than 25%; retained previous snapshot for review.")
            outcome = {**source, "state": "ok", "count": len(records), "fetchedAt": fetched_at, "attemptedAt": _now(), "error": None}
            with db:
                db.execute("DELETE FROM records WHERE source_id=?", (source["id"],))
                db.executemany(
                    "INSERT INTO records VALUES(?,?,?)",
                    [(r["id"], source["id"], json.dumps(r, ensure_ascii=False)) for r in records],
                )
                db.execute("INSERT OR REPLACE INTO sources VALUES(?,?)", (source["id"], json.dumps(outcome)))
        except Exception as exc:
            previous = db.execute("SELECT payload FROM sources WHERE id=?", (source["id"],)).fetchone()
            old = json.loads(previous[0]) if previous else {}
            outcome = {**source, "state": "error", "count": old.get("count", 0), "fetchedAt": old.get("fetchedAt"), "attemptedAt": _now(), "error": str(exc)}
            with db:
                db.execute("INSERT OR REPLACE INTO sources VALUES(?,?)", (source["id"], json.dumps(outcome)))
        outcomes.append(outcome)
        print(f"[rera-cmda] {source['id']} {outcome['state']} {outcome['count']}", flush=True)
        if not cache_dir:
            time.sleep(1)

    all_records = [json.loads(r[0]) for r in db.execute("SELECT payload FROM records ORDER BY source_id, id")]
    db.close()
    result = {
        "schemaVersion": 1,
        "generatedAt": _now(),
        "sources": outcomes,
        "records": all_records,
        "coverage": COVERAGE_TEXT,
    }
    out = live_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(out)
    with _snap_lock:
        _snap_cache["mtime"] = None
        _snap_cache["data"] = None
    return result


def _load_snapshot() -> dict:
    with _snap_lock:
        path = _current_path()
        if not path.exists():
            return {"schemaVersion": 1, "generatedAt": None, "sources": [], "records": [], "coverage": COVERAGE_TEXT}
        mtime = (str(path), path.stat().st_mtime)
        if _snap_cache["data"] is not None and _snap_cache["mtime"] == mtime:
            return _snap_cache["data"]
        data = json.loads(path.read_text(encoding="utf-8"))
        records = list(data.get("records") or [])
        records.sort(key=lambda r: (-_date_key(r), r.get("number") or ""))
        counts = {
            "CMDA": sum(1 for r in records if r.get("authority") == "CMDA"),
            "RERA": sum(1 for r in records if r.get("authority") == "RERA"),
        }
        facets = {}
        for auth in ("CMDA", "RERA"):
            sub = [r for r in records if r.get("authority") == auth]
            facets[auth] = {
                "kinds": sorted({r["kind"] for r in sub if r.get("kind")}),
                "years": sorted({r["year"] for r in sub if r.get("year")}, reverse=True),
            }
        wrapped = {
            "generatedAt": data.get("generatedAt"),
            "sources": data.get("sources") or [],
            "records": records,
            "coverage": data.get("coverage") or COVERAGE_TEXT,
            "counts": counts,
            "facets": facets,
        }
        _snap_cache["mtime"] = mtime
        _snap_cache["data"] = wrapped
        return wrapped


def filter_records(records: list[dict], authority: str, query: str = "", kind: str = "", year: str = "") -> list[dict]:
    """Filter CMDA or RERA records using identifier-compact matching plus multi-term text matching."""
    terms = [t for t in (query or "").strip().lower().split() if t]
    compact = _compact(query)
    kind_want = (kind or "").strip()
    year_want = (year or "").strip()
    out = []
    for r in records:
        if r.get("authority") != authority:
            continue
        if kind_want and r.get("kind") != kind_want:
            continue
        if year_want and r.get("year") != year_want:
            continue
        if not terms:
            out.append(r)
            continue
        if compact and (compact in _compact(r.get("number", "")) or compact in _compact(r.get("permit", ""))):
            out.append(r)
            continue
        hay = " ".join(str(r.get(k) or "") for k in ("number", "permit", "title", "promoter", "details", "approval")).lower()
        if all(t in hay for t in terms):
            out.append(r)
    return out


def search_records(authority: str = "RERA", query: str = "", kind: str = "", year: str = "",
                   page: int = 1, page_size: int = 12) -> dict:
    auth = "CMDA" if str(authority).upper() == "CMDA" else "RERA"
    snap = _load_snapshot()
    matches = filter_records(snap["records"], auth, query=query, kind=kind, year=year)
    ps = max(1, min(int(page_size or 12), 50))
    pg = max(1, int(page or 1))
    start = (pg - 1) * ps
    return {
        "authority": auth,
        "total": len(matches),
        "page": pg,
        "page_size": ps,
        "items": matches[start:start + ps],
        "kinds": snap["facets"][auth]["kinds"],
        "years": snap["facets"][auth]["years"],
        "counts": snap["counts"],
        "generated_at": snap["generatedAt"],
        "sources": snap["sources"],
        "coverage": snap["coverage"],
    }


def export_records(authority: str = "RERA", query: str = "", kind: str = "", year: str = "") -> dict:
    auth = "CMDA" if str(authority).upper() == "CMDA" else "RERA"
    snap = _load_snapshot()
    items = filter_records(snap["records"], auth, query=query, kind=kind, year=year)
    return {"authority": auth, "items": items[:EXPORT_MAX], "total": len(items), "truncated": len(items) > EXPORT_MAX}


def get_status() -> dict:
    snap = _load_snapshot()
    with _refresh_lock:
        st = dict(_refresh_state)
    return {
        **st,
        "counts": snap["counts"],
        "generated_at": snap["generatedAt"],
        "sources": snap["sources"],
        "coverage": snap["coverage"],
    }


def _set_progress(message: str) -> None:
    with _refresh_lock:
        _refresh_state["message"] = message


def _run_refresh_worker() -> None:
    try:
        result = refresh(progress=_set_progress)
        errors = [s for s in result["sources"] if s["state"] != "ok"]
        with _refresh_lock:
            _refresh_state.update(
                message=f"Refresh finished: {len(result['records']):,} records",
                error="Some sources failed; previous records retained. Check Sources & coverage." if errors else None,
            )
    except Exception as exc:
        with _refresh_lock:
            _refresh_state.update(error=str(exc), message="Refresh failed; previous snapshot retained")
    finally:
        with _refresh_lock:
            _refresh_state["running"] = False


def start_refresh() -> dict:
    with _refresh_lock:
        if _refresh_state["running"]:
            raise FetchError("A CMDA & TNRERA official-source refresh is already running.", 409)
        _refresh_state.update(running=True, error=None, message="Starting official-source refresh")
        snapshot = dict(_refresh_state)
    threading.Thread(target=_run_refresh_worker, daemon=True).start()
    return snapshot


if __name__ == "__main__":
    # Run from backend/fetcher:  python -m services.rera_cmda_service
    done = refresh(progress=print)
    failed = [x["id"] for x in done["sources"] if x["state"] != "ok"]
    print(f"{len(done['records']):,} records written to {live_path()}" + (f"; failed: {', '.join(failed)}" if failed else ""))
