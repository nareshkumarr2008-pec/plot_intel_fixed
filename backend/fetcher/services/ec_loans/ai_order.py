"""ai_order: providers to try, in order, that have a key."""
import os

from .ai_config import PROVIDER_KEYS


def ai_order() -> list[str]:
    """Providers to try, in order. AI_ORDER=claude,gemini,groq (default). Only those with a key are used."""
    order = [p.strip().lower() for p in os.environ.get("AI_ORDER", "claude,gemini,groq").split(",") if p.strip()]
    return [p for p in dict.fromkeys(order) if p in PROVIDER_KEYS and os.environ.get(PROVIDER_KEYS[p])]
