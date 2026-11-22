import re

from ..browser.click_text import _click_text
from ..browser.debug import _debug
from ..files.save_view import _save_view
from ..parse.visible_lines import _visible_lines
from ..state import S


def _read_gvalue(page, out):
    # 4) Guideline value: record what NEW text appears after the click (no guessing of headings),
    #    and keep a PDF / image if the viewer opens one.
    S["captured"].clear()
    before = set(_visible_lines(page))
    if _click_text(page, "G-Value", exact=True) or _click_text(page, "Guideline", exact=False):
        new = []
        for _ in range(20):                               # up to ~10 s
            page.wait_for_timeout(500)
            new = [l for l in _visible_lines(page) if l not in before]
            if any(re.search(r"\d", l) for l in new) and len(new) >= 2:
                page.wait_for_timeout(1000)               # let the rest of the table fill
                new = [l for l in _visible_lines(page) if l not in before]
                break
        out["guideline_text"] = "\n".join(new)[:1500]
        if S["captured"]:
            out["guideline_file"] = _save_view(page, "gvalue")
        print(f"[tngis] G-Value: {len(new)} new line(s) on screen{' + a file' if out.get('guideline_file') else ''}; "
              f"first: {new[:4]!r}", flush=True)
        if not new and not out.get("guideline_file"):
            out["guideline_error"] = f"G-Value showed nothing PlotChoice could read. Debug: {_debug('gvalue')}"
    else:
        print("[tngis] G-Value icon not found", flush=True)
        out["guideline_error"] = "G-Value icon not found."
