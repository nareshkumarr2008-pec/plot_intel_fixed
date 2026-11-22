"""_json_from: parse an AI reply into EC entries."""
import json
import re

from core.errors import FetchError

from .patterns import DOC_RE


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
