def _without_query(url: str) -> str:
    return url.split("?", 1)[0]
