from .patterns import _BAD_CAPTCHA_RE, _NIL_RE


def _page_answer(page):
    """Return ("nil", text) / ("captcha", text) / (None, "") from the page text."""
    try:
        body = page.locator("body").inner_text(timeout=3000)
    except Exception:
        return None, ""
    m = _NIL_RE.search(body)
    if m:
        return "nil", m.group(0).strip()
    m = _BAD_CAPTCHA_RE.search(body)
    if m:
        return "captcha", m.group(0).strip()
    return None, ""
