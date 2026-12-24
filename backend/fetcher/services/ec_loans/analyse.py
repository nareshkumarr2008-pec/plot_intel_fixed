"""analyse: read an EC PDF and report its loans."""
import os
from datetime import datetime

from core.errors import FetchError

from .ai_config import PROVIDER_NAMES
from .ai_order import first_reply
from .ec_marks import english_party, section_47a
from .find_loans import _when, find_loans
from .method_label import method_label
from .pdf_text import pdf_text
from .read_with_claude import read_with_claude
from .read_with_gemini import read_with_gemini
from .read_with_groq import read_with_groq
from .read_with_rules import read_with_rules

READERS = {"claude": read_with_claude, "gemini": read_with_gemini, "groq": read_with_groq}
NO_KEY_NOTE = ("EC_USE_AI is on but no AI key is set (ANTHROPIC_API_KEY / GEMINI_API_KEY / GROQ_API_KEY); "
               "used rules.")


def use_ai() -> bool:
    return os.environ.get("EC_USE_AI", "false").strip().lower() in ("1", "true", "yes")


def _short_ai_error(errors: list[str]) -> str:
    joined = "; ".join(errors)
    if "401" in joined or "invalid x-api-key" in joined.lower() or "authentication_error" in joined.lower():
        return "AI key invalid (401)"
    return joined[:120]


def _read_with_ai(text: str) -> tuple[list[dict] | None, str, str]:
    """(entries or None, method, note) from the first AI reader that succeeds."""
    entries, model, prov, errors = first_reply(lambda p, key: READERS[p](text, key))
    if entries is not None:
        print(f"[ec-loans] read by {PROVIDER_NAMES[prov]} ({model})", flush=True)
        return entries, method_label(prov, model), ""
    note = (f"AI unavailable ({_short_ai_error(errors)}); read by rules instead, so names were not read."
            if errors else NO_KEY_NOTE)
    print(f"[ec-loans] {note}", flush=True)
    return None, "rules", note


def _read(pdf_path: str) -> tuple[list[dict], str, str, str]:
    """(entries, method, note, text) of an EC PDF; read by AI when EC_USE_AI is on, else by rules."""
    if not os.path.exists(pdf_path):
        raise FetchError("The EC PDF is no longer available (fetched files are deleted after a while). "
                         "Fetch the EC again.", 404)
    text = pdf_text(pdf_path)
    if len(text.strip()) < 50:
        raise FetchError("This EC PDF has no readable text (it is a scanned image).", 422)

    entries, method, note = _read_with_ai(text) if use_ai() else (None, "rules", "")
    if entries is None:
        entries = read_with_rules(text)
        if note and any(e.get("executant") or e.get("claimant") for e in entries):
            note = note.replace("so names were not read.", "names were read from the document.")
    for e in entries:
        e.setdefault("executant_en", english_party(e.get("executant", "")))
        e.setdefault("claimant_en", english_party(e.get("claimant", "")))
    return entries, method, note, text


def analyse(pdf_path: str) -> dict:
    """Loans in an EC PDF and whether each was released."""
    entries, method, note, text = _read(pdf_path)
    out = find_loans(entries)
    out.update(method=method, note=note, text_chars=len(text),
               stamp_47a=section_47a(text, [e["doc_no"] for e in entries]))
    print(f"[ec-loans] {method}: {len(entries)} documents, {out['open_loans']} open loan(s)", flush=True)
    return out


def analyse_joined(parts: list[tuple[str, str]]) -> dict:
    """One loan check over the ECs of the same land from several offices: [(pdf path, office name)].

    Each entry and Section 47-A remark is marked with its office. Loans are matched across all of them, so a
    mortgage registered at the old office and released at the new one counts as released. Document numbers run per
    office, so two offices could reuse one; a release is matched by the number it names, as in one EC. The entries
    come out oldest first (each EC is in date order; the report takes the last transfer as the latest)."""
    entries, methods, notes, stamps, chars = [], [], [], [], 0
    for path, office in parts:
        got, method, note, text = _read(path)
        for e in got:
            e["office"] = office
        entries += got
        stamps += [{**s, "office": office} for s in section_47a(text, [e["doc_no"] for e in got])]
        methods.append(method)
        notes += [note] if note and note not in notes else []
        chars += len(text)
    entries.sort(key=lambda e: _when(e) or datetime.max)
    out = find_loans(entries)
    out.update(method=" + ".join(dict.fromkeys(methods)), note=" ".join(notes), text_chars=chars, stamp_47a=stamps,
               offices=[office for _, office in parts])
    print(f"[ec-loans] joined {len(parts)} ECs: {len(entries)} documents, {out['open_loans']} open loan(s)", flush=True)
    return out
