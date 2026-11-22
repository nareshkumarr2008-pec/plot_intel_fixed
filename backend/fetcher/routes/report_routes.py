"""AI-written summary for the land report.

The map sends only FACTS it has already worked out (survey, area, how many loans,
road-widening result, which checks were done or not). No owner names are sent.
The AI turns those facts into the summary paragraph, the "to confirm" items and
next steps. If no AI key is set, or the AI fails, the map uses its own wording.
"""
import asyncio
import json
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.errors import FetchError
from services import ec_loans

router = APIRouter(prefix="/api/report", tags=["report"])

PROMPT = """You write the summary section of a land due-diligence report for a plot in Tamil Nadu, India.
Use ONLY the facts below. Do not invent records, names, numbers or legal conclusions.
If a check was not done, say so plainly - never treat a missing check as a clean result.
Write in simple English for a land buyer. Use Indian terms (patta, EC, SRO, survey number).

Reply with JSON only:
{"headline": "one short verdict line (max 10 words)",
 "summary": "one paragraph, 4-7 sentences: what the plot is, what the EC shows (period, documents, loans and whether released), road widening result, what was not checked",
 "to_confirm": [{"title": "short title", "detail": "1-2 sentences", "source": "which record this comes from"}],
 "next_steps": ["short action", "..."]}
Give 2-5 to_confirm items and 3-6 next_steps.

FACTS:
"""


class SummaryRequest(BaseModel):
    facts: dict


def _write(facts: dict) -> dict:
    text = PROMPT + json.dumps(facts, ensure_ascii=False, indent=1)[:20000]
    raw, by, errors = "", "", []
    for prov in ec_loans.ai_order():
        key = os.environ[ec_loans.PROVIDER_KEYS[prov]]
        try:
            if prov == "claude":
                raw, model = ec_loans.claude_generate(text, key, temperature=0.2, max_tokens=2500)
            elif prov == "gemini":
                raw, model = ec_loans.gemini_generate([{"text": text}], key, temperature=0.2)
            else:
                model = ec_loans.model_for("groq")
                resp = ec_loans._post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    {"model": model, "temperature": 0.2, "max_tokens": 2000, "response_format": {"type": "json_object"},
                     "messages": [{"role": "user", "content": text}]},
                    {"Authorization": f"Bearer {key}"}, tries=2)
                raw = resp["choices"][0]["message"]["content"]
            by = f"{ec_loans.PROVIDER_NAMES[prov]} ({model})"
            break
        except FetchError as e:
            errors.append(f"{ec_loans.PROVIDER_NAMES[prov]}: {e}")
            raw = ""
    if not raw:
        if errors:
            raise FetchError("AI is busy – " + "; ".join(errors)[:200], 503)
        raise FetchError("No AI key (ANTHROPIC_API_KEY, GEMINI_API_KEY or GROQ_API_KEY) in the fetcher's environment.", 503)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < 0:
        raise FetchError("AI reply was not JSON", 502)
    out = json.loads(raw[start:end + 1])
    return {
        "headline": str(out.get("headline", ""))[:120],
        "summary": str(out.get("summary", ""))[:3000],
        "to_confirm": [{k: str(i.get(k, ""))[:400] for k in ("title", "detail", "source")}
                       for i in (out.get("to_confirm") or []) if isinstance(i, dict)][:6],
        "next_steps": [str(s)[:300] for s in (out.get("next_steps") or [])][:8],
        "written_by": by,
    }


@router.post("/summary")
async def summary(payload: SummaryRequest):
    try:
        return await asyncio.get_running_loop().run_in_executor(None, _write, payload.facts)
    except FetchError as e:
        raise HTTPException(status_code=e.status_code if hasattr(e, "status_code") else 502, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"AI summary failed: {e}")