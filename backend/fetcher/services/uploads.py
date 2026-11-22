"""Read an EC or Patta that the user uploads (instead of fetching it from the portal).

* EC   -> saved like a fetched EC, so the same loan check (ec_loans) and the same
          /api/ec/download/<id> link work. We also read the header: SRO, village,
          survey number(s) and search period.
* Patta -> patta number, district/taluk/village, survey rows (survey, sub-division,
          extent, land type) and owner lines, read from the PDF's text.

Text PDFs (downloaded from tnreginet / eservices) are read here with plain rules –
nothing leaves the computer. Scanned PDFs and photos have no text: they can only be
read by AI (Gemini), and only when UPLOAD_USE_AI=true is set in fetcher/.env, because
the document contains owners' names.
"""
import base64
import json
import os
import re
import uuid

from core.errors import FetchError
from services import ec_loans
from services.ec_service import DOWNLOAD_DIR as EC_DIR

MAX_BYTES = 15 * 1024 * 1024
PDF_MIME = "application/pdf"
IMAGE_MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _use_ai() -> bool:
    return os.environ.get("UPLOAD_USE_AI", "false").strip().lower() in ("1", "true", "yes")


# ---------------- helpers ----------------

def _decode(filename: str, data_b64: str) -> tuple[bytes, str]:
    try:
        raw = base64.b64decode(data_b64.split(",", 1)[-1], validate=False)
    except Exception:
        raise FetchError("The file could not be read (bad upload).", 400)
    if not raw:
        raise FetchError("The file is empty.", 400)
    if len(raw) > MAX_BYTES:
        raise FetchError("The file is larger than 15 MB.", 413)
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    if raw[:4] == b"%PDF":
        return raw, PDF_MIME
    if ext in IMAGE_MIME:
        return raw, IMAGE_MIME[ext]
    raise FetchError("Upload a PDF, or a photo (JPG/PNG) of the document.", 415)


def _text_of(path: str) -> str:
    try:
        return ec_loans.pdf_text(path)
    except FetchError:
        return ""


def detect_kind(text: str) -> str:
    t = text.lower()
    ec_score = sum(w in t for w in ("encumbrance", "வில்லங்க", "sub registrar", "s.r.o", "document no", "search period", "தேடுதல்"))
    patta_score = sum(w in t for w in ("patta", "பட்டா", "chitta", "சிட்டா", "nanjai", "punjai", "நஞ்சை", "புஞ்சை", "owner", "உரிமையாளர்"))
    if ec_score == patta_score == 0:
        return ""
    return "ec" if ec_score >= patta_score else "patta"


NEXT_LABEL = re.compile(r"\s+(?:Date|Survey|Village|S\.?\s*R\.?\s*O|Search|Taluk|District|Patta|Owner|Document"
                        r"|தேதி|கிராமம்|சர்வே)\b.*$", re.I)


def _after(label_re: str, text: str, value_re: str = r"([^\n:]{1,80})") -> str:
    m = re.search(label_re + r"\s*[/\w஀-௿ .]*?[:\-]\s*" + value_re, text, re.I)
    if not m:
        return ""
    v = re.sub(r"\s+", " ", m.group(1)).strip()
    return NEXT_LABEL.sub("", v).strip(" ,/")       # stop at the next label on the same line


# ---------------- EC ----------------

DATE = r"(\d{1,2}-[A-Za-z]{3}-\d{4})"


def read_ec_header(text: str) -> dict:
    """SRO, village, survey number(s), search period and nil-EC flag, from English or Tamil ECs."""
    from services.tamil import fix_order, to_latin, has_tamil
    flat = re.sub(r"\s+", " ", fix_order(text))
    head = {"sro": "", "reg_village": "", "survey": "", "from": "", "to": "", "nil": False}

    # --- Tamil EC: "சா.ப.அ: தியாகராய நகர்" · "கிராமம் சர்வே விவரம் <village> <surveys>" · "<d1> முதல் <d2> வரை"
    m = re.search(r"சா\.?\s*ப\.?\s*அ\.?\s*:\s*(.+?)\s+(?:சான்று எண்|மனு எண்|நாள்)", flat)
    if m:
        head["sro"] = m.group(1).strip()
    m = re.search(r"கிராமம்\s+சர்வே\s+விவரம்\s+(.+?)\s+(?:மனு\s+சொத்து|1\s+புத்தகம்|புத்தகம்)", flat)
    if m:
        val = m.group(1).strip()
        sm = re.search(r"\d", val)
        if sm:
            head["reg_village"] = val[:sm.start()].strip(" ,:")
            head["survey"] = re.sub(r"\s*,\s*", ", ", val[sm.start():].strip(" ,"))
        else:
            head["reg_village"] = val
    m = re.search(DATE + r"\s*முதல்\s*" + DATE + r"\s*வரை", flat)
    if m:
        head["from"], head["to"] = m.group(1), m.group(2)

    # --- English EC labels (only fill what is still missing)
    if not (head["from"] and head["to"]):
        period = re.search(r"Search\s*Period[^\n]*?" + DATE + r"\s*(?:-|to|To)\s*" + DATE, flat, re.I) \
            or re.search(r"தேடுதல்\s*காலம்[^\n]*?" + DATE + r"\s*-\s*" + DATE, flat)
        if period:
            head["from"], head["to"] = period.group(1), period.group(2)
    if not head["survey"]:
        survey = _after(r"Survey\s*Details", flat, r"([0-9A-Za-z/,\- ]{1,60})")
        head["survey"] = re.split(r"\s{2,}|\s(?=[A-Za-z]{4,})", survey)[0].strip(" ,") if survey else ""
    if not head["sro"]:
        head["sro"] = _after(r"S\.?\s*R\.?\s*O\.?", flat).split("  ")[0]
    if not head["reg_village"]:
        head["reg_village"] = _after(r"Village", flat).split("  ")[0]
    head["nil"] = bool(re.search(r"no\s+documents?\s+registered|nil\s+encumbrance|வில்லங்கம்\s+(?:எதுவும்\s+)?இல்லை", flat, re.I))
    # English spellings for display and for matching against English lists
    for k in ("sro", "reg_village"):
        if has_tamil(head[k]):
            head[k + "_en"] = to_latin(head[k]).title()
    return head


def _iso(d: str) -> str:
    from datetime import datetime
    try:
        return datetime.strptime(d.title(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return ""


def analyse_ec(sid: str, raw: bytes, mime: str, filename: str) -> dict:
    path = os.path.join(EC_DIR, f"{sid}.pdf")
    if mime != PDF_MIME:
        raise FetchError("An EC must be uploaded as the PDF from tnreginet.gov.in (photos of an EC are not supported yet).", 415)
    with open(path, "wb") as f:
        f.write(raw)
    text = _text_of(path)
    if len(text.strip()) < 50:
        if not _use_ai():
            raise FetchError("This EC PDF is a scan (no text). Upload the PDF downloaded from tnreginet.gov.in, "
                             "or set UPLOAD_USE_AI=true in fetcher/.env to read scans with Gemini.", 422)
        entries = _ai_read(raw, mime, ec_loans.AI_PROMPT.replace("EC text:\n", "The EC is attached."))
        loans = ec_loans.find_loans(ec_loans._json_from(json.dumps({"entries": entries})) if entries else [])
        loans.update(method=getattr(_ai_read, "last_method", "ai") + " · scan", note="", text_chars=0)
        head = {"sro": "", "reg_village": "", "survey": "", "from": "", "to": "", "nil": False}
    else:
        head = read_ec_header(text)
        loans = ec_loans.analyse(path)
        if head["nil"] and not loans["entries"]:
            loans["verdict"] = "No documents registered in the EC period."
    return {
        "kind": "ec", "filename": filename, "download_url": f"/api/ec/download/{sid}",
        "ec": {**head, "from": _iso(head["from"]) or head["from"], "to": _iso(head["to"]) or head["to"]},
        "loans": loans,
    }


# ---------------- Patta ----------------

EXTENT_RE = re.compile(r"\b(\d{1,3})\s*[-.]\s*(\d{1,2}(?:\.\d{1,2})?)\b")      # hectare - ares (e.g. 0 - 38.50)
SURVEY_ROW_RE = re.compile(r"^\s*(\d{1,4}[A-Z]?)\s*[/ ]\s*(\d{1,3}[A-Z]?\d?|-)\s+(.*)$", re.M)
LAND_WORDS = {"nanjai": "Nanjai (wet)", "நஞ்சை": "Nanjai (wet)", "punjai": "Punjai (dry)", "புஞ்சை": "Punjai (dry)",
              "manavari": "Manavari", "மானாவாரி": "Manavari", "natham": "Natham", "நத்தம்": "Natham"}


def read_patta_text(text: str) -> dict:
    flat = re.sub(r"[ \t]+", " ", text)
    fields = {}
    for key, labels in (("Patta number", [r"Patta\s*(?:No|Number)\.?", r"பட்டா\s*எண்"]),
                        ("District", [r"District", r"மாவட்டம்"]),
                        ("Taluk", [r"Taluk", r"வட்டம்"]),
                        ("Village", [r"Revenue\s*Village", r"Village", r"வருவாய்\s*கிராமம்", r"கிராமம்"])):
        for lab in labels:
            v = _after(lab, flat)
            if v:
                fields[key] = re.split(r"\s{2,}", v)[0]
                break
    rows = []
    for m in SURVEY_ROW_RE.finditer(flat):
        rest = m.group(3)
        ext = EXTENT_RE.search(rest)
        if not ext:
            continue
        land = next((v for k, v in LAND_WORDS.items() if k in rest.lower()), "")
        rows.append([m.group(1), m.group(2), f"{ext.group(1)} - {ext.group(2)}", land])
    if rows:
        rows.insert(0, ["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type"])
    types = sorted({r[3] for r in rows[1:] if r[3]}) or sorted({v for k, v in LAND_WORDS.items() if k in flat.lower()})
    if types and "Land type" not in fields:
        fields["Land type"] = ", ".join(types)
    owners = [re.sub(r"\s+", " ", m.group(1)).strip() for m in
              re.finditer(r"(?:Owner(?:'s)?\s*Name|உரிமையாளர்(?:கள்)?\s*பெயர்)\s*[:\-]?\s*([^\n]{2,80})", flat, re.I)]
    if owners:
        fields["Owner(s)"] = "; ".join(dict.fromkeys(owners))[:300]
    return {"fields": fields, "rows": rows,
            "surveys": [r[0] + ("" if r[1] in ("-", "") else "/" + r[1]) for r in rows[1:]]}


NAME_HEAD_RE = re.compile(r"பெயர்|name", re.I)
NOT_NAME_HEAD_RE = re.compile(r"தந்தை|கணவர்|father|husband|relation|உறவு|மாவட்ட|வட்ட|கிராம|district|taluk|village", re.I)


def owners_from_rows(rows: list) -> list:
    """Patta pages show owners as a table: a header cell 'உரிமையாளர் பெயர்' / 'Name', names below it.
    Returns the names in that column (father / husband columns are left out)."""
    out = []
    for i, row in enumerate(rows or []):
        if not isinstance(row, list):
            continue
        cols = [j for j, c in enumerate(row) if NAME_HEAD_RE.search(c or "") and not NOT_NAME_HEAD_RE.search(c or "") and len(c) < 40]
        if not cols:
            continue
        j = cols[0]
        for nxt in rows[i + 1:]:
            if not isinstance(nxt, list) or len(nxt) != len(row):
                break                                   # table ended
            v = re.sub(r"^\s*\d+\s*[.)]?\s*", "", (nxt[j] or "")).strip()
            if v and not re.fullmatch(r"[\d\s./-]+", v):
                out.append(v)
        if out:
            break
    return list(dict.fromkeys(out))


def patta_summary(raw_text: str, rows: list) -> dict:
    """Fields the land report uses (Owner(s), Land type, survey rows) from a Patta fetched from eservices.
    Same reader as an uploaded Patta, plus the owner column of the page's table."""
    out = read_patta_text(raw_text or "")
    if "Owner(s)" not in out["fields"]:
        names = owners_from_rows(rows)
        if names:
            out["fields"]["Owner(s)"] = "; ".join(names)[:300]
    return out


PATTA_PROMPT = """This is a Tamil Nadu Patta / Chitta land record (Tamil and/or English).
Write District, Taluk and Village in ENGLISH letters, spelled the way Tamil Nadu government websites
spell them (e.g. "Tiruvarur", "Nannilam", "Thuthukudi"), and put the Tamil as printed in the "(Tamil)" fields.
Owner names: copy as printed (Tamil is fine) and add an English spelling in brackets.
Reply with JSON only:
{"fields": {"Patta number": "", "District": "", "Taluk": "", "Village": "", "District (Tamil)": "", "Taluk (Tamil)": "",
            "Village (Tamil)": "", "Owner(s)": "", "Land type": ""},
 "rows": [["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type"], ["...", "...", "...", "..."]]}
Copy values as written. Leave anything you cannot read empty. Do not guess."""


def analyse_patta(sid: str, raw: bytes, mime: str, filename: str) -> dict:
    path = os.path.join(UPLOAD_DIR, f"{sid}{'.pdf' if mime == PDF_MIME else '.img'}")
    with open(path, "wb") as f:
        f.write(raw)
    text = _text_of(path) if mime == PDF_MIME else ""
    method = "rules"
    out = read_patta_text(text) if len(text.strip()) >= 50 else {"fields": {}, "rows": [], "surveys": []}
    if not out["fields"] and not out["rows"]:
        if not _use_ai():
            raise FetchError("Could not read this Patta (scanned PDF or photo, or an unusual layout). "
                             "Upload the Patta PDF from eservices.tn.gov.in, or set UPLOAD_USE_AI=true in fetcher/.env "
                             "to read scans and photos with Gemini.", 422)
        res = _ai_read(raw, mime, PATTA_PROMPT, want="object")
        out = {"fields": {k: str(v) for k, v in (res.get("fields") or {}).items() if v},
               "rows": [list(map(str, r)) for r in (res.get("rows") or []) if isinstance(r, list)]}
        out["surveys"] = [r[0] + ("" if len(r) < 2 or r[1] in ("-", "") else "/" + r[1]) for r in out["rows"][1:]]
        method = getattr(_ai_read, "last_method", "ai")
    return {"kind": "patta", "filename": filename, "method": method, "patta": out}


# ---------------- AI (only with UPLOAD_USE_AI=true) ----------------

def _ai_read(raw: bytes, mime: str, prompt: str, want: str = "entries"):
    """Read a scanned PDF / photo with the first provider in AI_ORDER that can read files (Claude, Gemini)."""
    txt, errors, used = "", [], ""
    for prov in [p for p in ec_loans.ai_order() if p in ("claude", "gemini")]:
        key = os.environ[ec_loans.PROVIDER_KEYS[prov]]
        try:
            if prov == "claude":
                txt, model = ec_loans.claude_generate(prompt + "\nReply with JSON only.", key, attachment=(raw, mime))
            else:
                txt, model = ec_loans.gemini_generate(
                    [{"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode()}}, {"text": prompt}], key)
            used = ec_loans.method_label(prov, model)
            print(f"[upload] read by {ec_loans.PROVIDER_NAMES[prov]} ({model})", flush=True)
            break
        except FetchError as e:
            errors.append(f"{ec_loans.PROVIDER_NAMES[prov]}: {e}")
    if not txt:
        raise FetchError("AI could not read the document: " + ("; ".join(errors) or
                         "UPLOAD_USE_AI is on but no ANTHROPIC_API_KEY or GEMINI_API_KEY is set in fetcher/.env."), 503)
    _ai_read.last_method = used
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        raise FetchError("AI could not read the document.", 502)
    obj = json.loads(m.group(0))
    return obj.get("entries", []) if want == "entries" else obj


# ---------------- entry point ----------------

def analyse_upload(kind: str, filename: str, data_b64: str) -> dict:
    raw, mime = _decode(filename or "upload", data_b64)
    sid = str(uuid.uuid4())
    if kind not in ("ec", "patta"):
        text = ""
        if mime == PDF_MIME:
            tmp = os.path.join(UPLOAD_DIR, f"{sid}.probe.pdf")
            with open(tmp, "wb") as f:
                f.write(raw)
            text = _text_of(tmp)
            os.remove(tmp)
        kind = detect_kind(text)
        if not kind:
            raise FetchError("Could not tell whether this is an EC or a Patta. Choose the type and upload again.", 422)
    print(f"[upload] {kind}: {filename} ({len(raw) // 1024} KB)", flush=True)
    return analyse_ec(sid, raw, mime, filename) if kind == "ec" else analyse_patta(sid, raw, mime, filename)