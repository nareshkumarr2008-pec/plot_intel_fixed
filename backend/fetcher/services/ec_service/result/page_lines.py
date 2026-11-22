def _page_lines(page) -> list:
    try:
        text = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return []
    return [" ".join(l.split()) for l in text.splitlines() if 3 < len(l.strip()) < 300]
