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
    "அடமானம்", "அடைமானம்", "உரிமை ஆவணங்களின் ஒப்படைப்பு", "ஒப்படைப்பு", "ஈடு", "அடமான",
]
CLOSE_WORDS = [
    "mortgage receipt", "receipt", "release", "discharge", "reconveyance", "re-conveyance",
    "cancellation", "redemption", "satisfaction",
    "ரசீது", "விடுதலை", "விடுவிப்பு", "ரத்து",
]
OTHER_WORDS = {
    "sale": ["sale deed", "conveyance", "sale", "கிரயம்", "கிரைய", "விற்பனை", "உரிமை மாற்றம்"],
    "gift": ["gift", "settlement", "தானம்", "தான", "செட்டில்மெண்ட்"],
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


SHORT_DOC_RE = re.compile(r"(?<![\d/])(\d{1,6})\s*/\s*(\d{2})(?![\d/])")
PREV_RE = re.compile(r"(?:முந்தைய ஆவண எண்|previous document(?: no\.?| number)?|prev\.? doc(?:ument)?)\s*[:\-]?\s*([0-9/,\s\-]{1,80})", re.I)
CONSID_RE = re.compile(r"(?:கைமாற்றுத் தொகை|consideration(?: value)?)\s*:?\s*(?:ரூ\.?|rs\.?|₹)?\s*([\d,]{3,})?", re.I)
# a document number is a reference (not a row) when it comes right after a "previous document" label,
# alone or in a comma-separated list: "முந்தைய ஆவண எண்: 1286/1932, 413/1933"
NOT_A_ROW_RE = re.compile(r"(?:முந்தைய ஆவண எண்|previous document(?: no\.?| number)?|prev\.? doc(?:ument)?)\s*[:\-]?\s*"
                          r"(?:\d{1,6}\s*/\s*\d{2,4}\s*,\s*)*$", re.I)


def _short_year(y: str) -> str:
    n = int(y)
    return str(1900 + n if n > 30 else 2000 + n)


def _refs_from_prev_label(block: str) -> list[str]:
    """Documents named after 'Previous document no' / 'முந்தைய ஆவண எண்' (also '1399/ 87')."""
    out = []
    for m in PREV_RE.finditer(block):
        val = m.group(1)
        for r in DOC_RE.finditer(val):
            out.append(f"{int(r.group(1))}/{r.group(2)}")
        for r in SHORT_DOC_RE.finditer(val):
            out.append(f"{int(r.group(1))}/{_short_year(r.group(2))}")
    return out


def read_with_rules(text: str) -> list[dict]:
    """Cut the EC text into one block per registered document and read each block.
    Works for English and Tamil TNREGINET ECs. Each row starts with the document number
    (e.g. 1234/2015) followed closely by its dates. Document numbers written after
    'previous document' / certificate labels are references, not rows."""
    from services.tamil import fix_order
    flat = re.sub(r"\s+", " ", fix_order(text))
    nums = list(DOC_RE.finditer(flat))
    starts, first_seen = [], set()
    for k, m in enumerate(nums):
        doc = f"{int(m.group(1))}/{m.group(2)}"
        stop = nums[k + 1].start() if k + 1 < len(nums) else len(flat)
        before = flat[max(0, m.start() - 60): m.start()]
        if NOT_A_ROW_RE.search(before):
            continue                                   # "முந்தைய ஆவண எண்: 1399/1987" is a reference
        # a row start: a date follows BEFORE any other document number, and it isn't a repeat
        if doc not in first_seen and DATE_RE.search(flat[m.end(): min(stop, m.end() + 150)]):
            starts.append(m)
            first_seen.add(doc)
    entries, seen = [], set()
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else min(len(flat), m.end() + 2500)
        block = flat[m.start(): end][:3000]
        low = block.lower()
        # the document type is the FIRST type word after the number (longer phrase wins a tie)
        hits = [(low.find(w), -len(w), w) for w in ALL_WORDS if w in low]
        if not hits:
            continue
        nature = min(hits)[2]
        doc = f"{int(m.group(1))}/{m.group(2)}"
        if doc in seen:
            continue
        seen.add(doc)
        refs = _refs_from_prev_label(block) + [f"{int(r.group(1))}/{r.group(2)}" for r in DOC_RE.finditer(block[len(m.group(0)):])]
        d = DATE_RE.search(block)
        c = CONSID_RE.search(block)
        a = AMOUNT_RE.search(block)
        amount = (c.group(1) or "") if c else (a.group(1) if a else "")
        entries.append({
            "doc_no": doc, "date": d.group(0) if d else "", "nature": nature,
            "executant": "", "claimant": "", "amount": amount.strip(","),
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
            if e.code in (429, 500, 503, 529) and attempt < tries - 1:
                wait = int(e.headers.get("retry-after") or 0) or 8 * (attempt + 1)
                print(f"[ai] busy ({e.code}), waiting {wait}s", flush=True)
                time.sleep(min(wait, 30))
                continue
            busy = e.code in (429, 500, 503, 529)
            raise FetchError(f"AI {'busy' if busy else 'request failed'} ({e.code}): {detail}", 503 if busy else 502)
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


# ---------- AI providers and models (all set in fetcher/.env) ----------
PROVIDER_KEYS = {"claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}
PROVIDER_NAMES = {"claude": "Claude", "gemini": "Gemini", "groq": "Groq"}
DEFAULT_MODELS = {"claude": "claude-sonnet-5-5", "gemini": "gemini-3.5-flash-lite", "groq": "openai/gpt-oss-120b"}


def model_for(provider: str) -> str:
    env = {"claude": "CLAUDE_MODEL", "gemini": "GEMINI_MODEL", "groq": "GROQ_MODEL"}[provider]
    return os.environ.get(env, "").strip() or DEFAULT_MODELS[provider]


def ai_order() -> list[str]:
    """Providers to try, in order. AI_ORDER=claude,gemini,groq (default). Only those with a key are used."""
    order = [p.strip().lower() for p in os.environ.get("AI_ORDER", "claude,gemini,groq").split(",") if p.strip()]
    return [p for p in dict.fromkeys(order) if p in PROVIDER_KEYS and os.environ.get(PROVIDER_KEYS[p])]


def method_label(provider: str, model: str) -> str:
    return f"ai:{provider} ({model})"


def gemini_models() -> list[str]:
    # your GEMINI_MODEL first, then a second model to switch to when it is overloaded
    return [m for m in dict.fromkeys([model_for("gemini"), "gemini-3.5-flash-lite", "gemini-3.8-flash"]) if m]


def gemini_generate(parts: list, key: str, temperature: float = 0) -> tuple[str, str]:
    """Ask Gemini, trying the next model when one is overloaded (503/429).
    Returns (reply text, model used). Raises FetchError(503) if every model is busy."""
    last = None
    for model in gemini_models():
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = _post(url, {"contents": [{"parts": parts}],
                               "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}},
                         {"x-goog-api-key": key}, tries=2)
        except FetchError as e:
            if getattr(e, "status_code", 0) == 503:
                print(f"[ai] {model} is busy – trying the next model", flush=True)
                last = e
                continue
            raise
        out = (resp.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in out), model
    raise FetchError(f"all Gemini models busy ({', '.join(gemini_models())})", 503) if last else \
        FetchError("Gemini is busy. Try again in a minute.", 503)


def read_with_gemini(text: str, key: str) -> tuple[list[dict], str]:
    reply, model = gemini_generate([{"text": AI_PROMPT + text[:120000]}], key)
    return _json_from(reply), model


def claude_generate(text: str, key: str, attachment: tuple[bytes, str] | None = None,
                    temperature: float = 0, max_tokens: int = 8000) -> tuple[str, str]:
    """Claude Messages API. attachment = (file bytes, mime) for a PDF or image.
    Returns (reply text, model). Overloaded (529) / rate-limited (429) -> FetchError(503)."""
    import base64
    content = []
    if attachment:
        raw, mime = attachment
        block = "document" if mime == "application/pdf" else "image"
        content.append({"type": block, "source": {"type": "base64", "media_type": mime,
                                                   "data": base64.b64encode(raw).decode()}})
    content.append({"type": "text", "text": text})
    model = model_for("claude")
    try:
        resp = _post("https://api.anthropic.com/v1/messages",
                     {"model": model, "max_tokens": max_tokens,          # no temperature: newer Claude models reject it
                      "messages": [{"role": "user", "content": content}]},
                     {"x-api-key": key, "anthropic-version": "2023-06-01"}, tries=2)
    except FetchError as e:
        if "(529)" in str(e):
            raise FetchError("Claude is overloaded (529)", 503)
        raise
    reply = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")
    return reply, model


def read_with_claude(text: str, key: str) -> tuple[list[dict], str]:
    reply, model = claude_generate(AI_PROMPT + text[:150000], key)
    return _json_from(reply), model


def read_with_groq(text: str, key: str) -> tuple[list[dict], str]:
    model = model_for("groq")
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
    return list(uniq.values()), model


# ---------- the loan decision (same for both readers) ----------

def _norm_doc(s: str) -> str:
    m = DOC_RE.search(s or "")
    return f"{int(m.group(1))}/{m.group(2)}" if m else (s or "").strip()


def _when(e: dict):
    from datetime import datetime
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime((e.get("date") or "").strip().title(), fmt)
        except ValueError:
            pass
    m = DOC_RE.search(e.get("doc_no", ""))
    return datetime(int(m.group(2)), 1, 1) if m else None


def find_loans(entries: list[dict]) -> dict:
    for e in entries:
        e["doc_no"] = _norm_doc(e["doc_no"])
        e["kind"] = classify(e.get("nature", ""))
        e["refers_to"] = [_norm_doc(r) for r in e.get("refers_to", []) if _norm_doc(r) != e["doc_no"]]
    loans = [e for e in entries if e["kind"] == "loan"]
    closers = [e for e in entries if e["kind"] == "loan closed"]
    closed_by = {l["doc_no"]: [] for l in loans}
    loan_nos = set(closed_by)
    unmatched = []
    for c in closers:                                    # 1) the receipt names the loan's document number
        named = [r for r in c["refers_to"] if r in loan_nos]
        for r in named:
            closed_by[r].append(c["doc_no"])
        if not named:
            unmatched.append(c)
    for c in sorted(unmatched, key=lambda x: _when(x) or 0):
        # 2) some receipts name the owner's title deed instead of the loan (seen in real TNREGINET ECs):
        #    close the most recent loan registered before the receipt that is still open
        cw = _when(c)
        open_before = [l for l in loans if not closed_by[l["doc_no"]] and (cw is None or (_when(l) and _when(l) <= cw))]
        if open_before:
            target = max(open_before, key=lambda l: _when(l) or 0)
            closed_by[target["doc_no"]].append(f'{c["doc_no"]} (matched by date)')
            c["matched_by_date"] = target["doc_no"]
    out_loans = []
    for l in loans:
        status = "closed" if closed_by[l["doc_no"]] else "open"
        l["status"] = status
        out_loans.append({**l, "status": status, "closed_by": closed_by[l["doc_no"]]})
    still_unmatched = [c["doc_no"] for c in closers if not any(c["doc_no"] in s for v in closed_by.values() for s in v)]
    open_n = sum(1 for l in out_loans if l["status"] == "open")
    if not entries:
        verdict = "No documents could be read from this EC."
    elif open_n:
        verdict = f"{open_n} loan(s) with no release in this EC."
    elif out_loans:
        verdict = "All loans in this EC have a matching receipt/release."
    else:
        verdict = "No loan (mortgage) documents in this EC."
    return {"verdict": verdict, "open_loans": open_n, "loans": out_loans,
            "unmatched_closers": still_unmatched, "entries": entries}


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
        notes = []
        readers = {"claude": read_with_claude, "gemini": read_with_gemini, "groq": read_with_groq}
        for prov in ai_order():
            try:
                entries, model = readers[prov](text, os.environ[PROVIDER_KEYS[prov]])
                method = method_label(prov, model)
                print(f"[ec-loans] read by {PROVIDER_NAMES[prov]} ({model})", flush=True)
                break
            except FetchError as e:
                notes.append(f"{PROVIDER_NAMES[prov]}: {e}")
        if entries is None:
            note = ("AI unavailable (" + "; ".join(notes)[:200] + "); read by rules instead – names not read."
                    if notes else "EC_USE_AI is on but no AI key is set (ANTHROPIC_API_KEY / GEMINI_API_KEY / GROQ_API_KEY); used rules.")
            print(f"[ec-loans] {note}", flush=True)
    if entries is None:
        entries = read_with_rules(text)
    out = find_loans(entries)
    out.update(method=method, note=note, text_chars=len(text))
    print(f"[ec-loans] {method}: {len(entries)} documents, {out['open_loans']} open loan(s)", flush=True)
    return out