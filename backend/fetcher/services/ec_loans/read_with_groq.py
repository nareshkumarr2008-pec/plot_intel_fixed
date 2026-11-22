"""read_with_groq: read EC text with Groq."""
from .ai_prompt import AI_PROMPT
from .json_from import _json_from
from .model_for import model_for
from .post import _post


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
