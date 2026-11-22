"""be_gentle: per-context 429 counter, diagnostics log and optional resource blocking."""
from .rate_state import BLOCK_TYPES, _diag, _rate_hits


def be_gentle(context, block=None) -> None:
    """Call once per browser context. Counts 429 responses and keeps a short log of
    console errors / failed requests for error messages.
    Nothing is blocked by default any more: Playwright's request interception made the
    page behave differently from your normal Chrome (set ESERVICES_BLOCK=image,font to re-enable)."""
    key = id(context)
    _rate_hits[key] = 0
    log = _diag.setdefault(key, [])

    def _on_response(r):
        if r.status == 429:
            _rate_hits[key] = _rate_hits.get(key, 0) + 1
        if r.status >= 400 and len(log) < 40:
            log.append(f"HTTP {r.status} {r.url.split('?')[0][-70:]}")
    context.on("response", _on_response)
    context.on("requestfailed", lambda rq: len(log) < 40 and log.append(
        f"failed {rq.url.split('?')[0][-70:]} ({rq.failure})"))

    def _watch(page):
        page.on("console", lambda m: m.type == "error" and len(log) < 40 and log.append(f"console: {m.text[:150]}"))
        page.on("pageerror", lambda e: len(log) < 40 and log.append(f"js error: {str(e)[:150]}"))
    for pg in context.pages:
        _watch(pg)
    context.on("page", _watch)

    if BLOCK_TYPES:
        context.route("**/*", lambda route: route.abort()
                      if route.request.resource_type in BLOCK_TYPES else route.continue_())
