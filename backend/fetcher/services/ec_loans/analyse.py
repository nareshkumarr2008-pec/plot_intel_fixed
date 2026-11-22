"""analyse: read an EC PDF and report its loans."""
import os

from core.errors import FetchError

from .ai_config import PROVIDER_KEYS, PROVIDER_NAMES
from .ai_order import ai_order
from .find_loans import find_loans
from .method_label import method_label
from .pdf_text import pdf_text
from .read_with_claude import read_with_claude
from .read_with_gemini import read_with_gemini
from .read_with_groq import read_with_groq
from .read_with_rules import read_with_rules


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
