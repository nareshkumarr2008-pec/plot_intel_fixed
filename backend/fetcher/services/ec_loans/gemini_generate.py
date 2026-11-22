"""gemini_generate: ask Gemini, trying the next model when one is overloaded."""
from core.errors import FetchError

from .model_for import model_for
from .post import _post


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
