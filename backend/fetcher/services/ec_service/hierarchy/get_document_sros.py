import json

from ..paths import DOCUMENT_SRO_PATH

_document_sro_cache: list[dict] | None = None


def get_document_sros() -> list[dict]:
    global _document_sro_cache
    if _document_sro_cache is None:
        with open(DOCUMENT_SRO_PATH, "r", encoding="utf-8") as f:
            _document_sro_cache = json.load(f)
    return _document_sro_cache
