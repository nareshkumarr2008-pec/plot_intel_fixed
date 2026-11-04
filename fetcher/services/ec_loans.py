"""Find loans (mortgages) in a TNREGINET EC PDF.

How a loan shows up in an EC:
  * the loan itself is registered as a "Mortgage", "Simple Mortgage",
    "Deposit of Title Deeds", "Memorandum of Deposit" ... document;
  * when it is repaid, a "Receipt", "Release", "Discharge" or "Cancellation"
    document is registered, and it names the mortgage's document number.
So: every mortgage document with no later receipt/release naming it = an
open loan (as far as the EC shows).

Two ways to read the EC:
  rules (default) - runs here, no AI, nothing leaves your computer.
  ai              - set EC_USE_AI=true in fetcher/.env. The EC text goes to
                    Gemini (GEMINI_API_KEY) or Groq (GROQ_API_KEY). Better at
                    messy tables, but the EC contains people's names: on free
                    plans the provider may use what you send.
Either way the open/closed decision below is made by the same plain code.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from core.errors import FetchError

# ---------- reading the PDF ----------

def pdf_text(path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise FetchError("pypdf is not installed. Run: pip install pypdf", 500)
    try:
        reader = PdfReader(path)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        raise FetchError(f"Could not read the EC PDF: {e}", 500)


# ---------- what each document type means ----------

LOAN_WORDS = [
    "deposit of title deed", "title deed", "memorandum of deposit", "equitable mortgage",
    "simple mortgage", "usufructuary mortgage", "english mortgage", "mortgage", "hypothecation",
    "அடமானம்", "ஒப்படைப்பு", "ஈடு",
]
CLOSE_WORDS = [
    "mortgage receipt", "receipt", "release", "discharge", "reconveyance", "re-conveyance",
    "cancellation", "redemption", "satisfaction",
    "ரசீது", "விடுதலை", "விடுவிப்பு", "ரத்து",
]
OTHER_WORDS = {
    "sale": ["sale deed", "conveyance", "sale", "கிரயம்", "விற்பனை"],
    "gift": ["gift", "settlement", "தானம்", "செட்டில்மெண்ட்"],
    "partition": ["partition", "பாகப்பிரிவினை"],
    "lease": ["lease", "குத்தகை"],
    "power of attorney": ["power of attorney", "power", "அதிகார"],
    "agreement": ["agreement", "ஒப்பந்தம்"],
    "will": ["will", "உயில்"],
}


def classify(nature: str) -> str:
    n = (nature or "").lower()
    if any(w in n for w in CLOSE_WORDS):
        return "loan closed"          # check before LOAN_WORDS: "mortgage receipt"
    if any(w in n for w in LOAN_WORDS):
        return "loan"
    for kind, words in OTHER_WORDS.items():
        if any(w in n for w in words):
            return kind
    return "other"


# ---------- rules reader ----------

DOC_RE = re.compile(r"(?<![\d/])(\d{1,6})\s*/\s*((?:19|20)\d{2})(?![\d/])")
DATE_RE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2}|[A-Za-z]{3})[-/.]((?:19|20)\d{2})\b")
AMOUNT_RE = re.compile(r"(?:rs\.?|₹|ரூ\.?)\s*([\d,]+(?:\.\d+)?)", re.I)
ALL_WORDS = sorted(set(LOAN_WORDS + CLOSE_WORDS + [w for ws in OTHER_WORDS.values() for w in ws]),
                   key=len, reverse=True)


def read_with_rules(text: str) -> list[dict]:
    """Cut the EC text into one block per registered document and read each block.
    In a TNREGINET EC each row starts with the document number (e.g. 1234/2015)
    followed closely by its dates. Document numbers WITHOUT a date right after them
    are references to other documents (e.g. the mortgage a receipt closes)."""
    flat = re.sub(r"[ \t]+", " ", text)
    nums = list(DOC_RE.finditer(flat))
    starts, first_seen = [], set()
    for k, m in enumerate(nums):
        doc = f"{int(m.group(1))}/{m.group(2)}"
        stop = nums[k + 1].start() if k + 1 < len(nums) else len(flat)
        # a row start: a date follows BEFORE any other document number, and it isn't a repeat
        if doc not in first_seen and DATE_RE.search(flat[m.end(): min(stop, m.end() + 150)]):
            starts.append(m)
            first_seen.add(doc)
    entries, seen = [], set()
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else min(len(flat), m.end() + 1500)
        block = flat[m.start(): end][:2000]
        low = block.lower()
        nature = next((w for w in ALL_WORDS if w in low), "")
        if not nature:
            continue
        doc = f"{int(m.group(1))}/{m.group(2)}"
        if doc in seen:
            continue
        seen.add(doc)
        refs = [f"{int(r.group(1))}/{r.group(2)}" for r in DOC_RE.finditer(block[len(m.group(0)):])]
        d = DATE_RE.search(block)
        a = AMOUNT_RE.search(block)
        entries.append({
            "doc_no": doc, "date": d.group(0) if d else "", "nature": nature,
            "executant": "", "claimant": "", "amount": a.group(1) if a else "",
            "refers_to": [x for x in dict.fromkeys(refs) if x != doc],
        })
    return entries


# ---------- AI reader (optional) ----------

AI_PROMPT = """You are reading the text of a Tamil Nadu Encumbrance Certificate (EC) from tnreginet.gov.in.
The text may be in English and/or Tamil, and table columns may be jumbled.
List EVERY registered document in it. Reply with JSON only, in this shape:
{"entries": [{"doc_no": "1234/2015", "date": "registration date as written",
  "nature": "nature of document exactly as written (e.g. Sale, Mortgage, Deposit of Title Deeds, Receipt, Release)",
  "executant": "name(s) of executant", "claimant": "name(s) of claimant (for a loan: the bank or lender)",
  "amount": "consideration / loan amount as written, digits only",
  "refers_to": ["document numbers this document mentions as previous/related documents"]}]}
Leave a field empty rather than guessing. Do not invent documents.

EC text:
"""


def _post(url: str, body: dict, headers: dict, tries: int = 4) -> dict:
    data = json.dumps(body).encode()
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code in (429, 503) and attempt < tries - 1:
                wait = int(e.headers.get("retry-after") or 0) or 10 * (attempt + 1)
                print(f"[ec-loans] AI busy ({e.code}), waiting {wait}s", flush=True)
                time.sleep(min(wait, 60))
                continue
            raise FetchError(f"AI request failed ({e.code}): {detail}", 502)
        except urllib.error.URLError as e:
            raise FetchError(f"AI not reachable: {e.reason}", 502)
    raise FetchError("AI stayed busy. Try again in a minute.", 503)


def _json_from(text: str) -> list[dict]:
    text = (text or "").strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise FetchError("AI reply was not JSON", 502)
    obj = json.loads(m.group(0))
    out = []
    for e in obj.get("entries", []):
        if not isinstance(e, dict) or not e.get("doc_no"):
            continue
        refs = e.get("refers_to") or []
        if isinstance(refs, str):
            refs = [x.group(0) for x in DOC_RE.finditer(refs)]
        out.append({k: str(e.get(k) or "") for k in ("doc_no", "date", "nature", "executant", "claimant", "amount")}
                   | {"refers_to": [str(x) for x in refs]})
    return out


def read_with_gemini(text: str, key: str) -> list[dict]:
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    resp = _post(url, {"contents": [{"parts": [{"text": AI_PROMPT + text[:120000]}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0}},
                 {"x-goog-api-key": key})
    parts = (resp.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return _json_from("".join(p.get("text", "") for p in parts))


def read_with_groq(text: str, key: str) -> list[dict]:
    model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    entries, size = [], 5000           # free plan: ~8K tokens per minute, so small pieces
    pieces = [text[i:i + size + 300] for i in range(0, max(len(text), 1), size)]
    for n, piece in enumerate(pieces, 1):
        print(f"[ec-loans] Groq piece {n}/{len(pieces)}", flush=True)
        resp = _post("https://api.groq.com/openai/v1/chat/completions",
                     {"model": model, "temperature": 0, "max_tokens": 3000,
                      "response_format": {"type": "json_object"},
                      "messages": [{"role": "user", "content": AI_PROMPT + piece}]},
                     {"Authorization": f"Bearer {key}"})
        entries += _json_from(resp["choices"][0]["message"]["content"])
    uniq = {}
    for e in entries:
        uniq.setdefault(e["doc_no"].replace(" ", ""), e)
    return list(uniq.values())


# ---------- the loan decision (same for both readers) ----------

def _norm_doc(s: str) -> str:
    m = DOC_RE.search(s or "")
    return f"{int(m.group(1))}/{m.group(2)}" if m else (s or "").strip()


def find_loans(entries: list[dict]) -> dict:
    for e in entries:
        e["doc_no"] = _norm_doc(e["doc_no"])
        e["kind"] = classify(e.get("nature", ""))
        e["refers_to"] = [_norm_doc(r) for r in e.get("refers_to", []) if _norm_doc(r) != e["doc_no"]]
    closers = [e for e in entries if e["kind"] == "loan closed"]
    loans = []
    for e in entries:
        if e["kind"] != "loan":
            continue
        closed_by = [c["doc_no"] for c in closers if e["doc_no"] in c["refers_to"]]
        status = "closed" if closed_by else "open"
        loans.append({**e, "status": status, "closed_by": closed_by})
        e["status"] = status
    # receipts/releases that name no mortgage we found: show them, they may close an older loan
    unmatched = [c["doc_no"] for c in closers if not any(c["doc_no"] in l["closed_by"] for l in loans)]
    open_n = sum(1 for l in loans if l["status"] == "open")
    if not entries:
        verdict = "No documents could be read from this EC."
    elif open_n:
        verdict = f"{open_n} loan(s) with no release in this EC."
    elif loans:
        verdict = "All loans in this EC have a matching receipt/release."
    else:
        verdict = "No loan (mortgage) documents in this EC."
    return {"verdict": verdict, "open_loans": open_n, "loans": loans,
            "unmatched_closers": unmatched, "entries": entries}


def analyse(pdf_path: str) -> dict:
    if not os.path.exists(pdf_path):
        raise FetchError("EC PDF not found (it is deleted after a while). Fetch the EC again.", 404)
    text = pdf_text(pdf_path)
    if len(text.strip()) < 50:
        raise FetchError("This EC PDF has no readable text (scanned image).", 422)

    method, note = "rules", ""
    use_ai = os.environ.get("EC_USE_AI", "false").strip().lower() in ("1", "true", "yes")
    entries = None
    if use_ai:
        try:
            if os.environ.get("GEMINI_API_KEY"):
                entries, method = read_with_gemini(text, os.environ["GEMINI_API_KEY"]), "ai:gemini"
            elif os.environ.get("GROQ_API_KEY"):
                entries, method = read_with_groq(text, os.environ["GROQ_API_KEY"]), "ai:groq"
            else:
                note = "EC_USE_AI is on but no GEMINI_API_KEY / GROQ_API_KEY was found; used rules."
        except FetchError as e:
            note = f"AI failed ({e.message if hasattr(e, 'message') else e}); used rules instead."
            entries = None
    if entries is None:
        entries = read_with_rules(text)
    out = find_loans(entries)
    out.update(method=method, note=note, text_chars=len(text))
    print(f"[ec-loans] {method}: {len(entries)} documents, {out['open_loans']} open loan(s)", flush=True)
    return out