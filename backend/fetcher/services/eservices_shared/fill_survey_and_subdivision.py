"""fill_survey_and_subdivision: type the survey number and pick the sub-division."""
import re

from core.errors import FetchError

from .options import _options


def fill_survey_and_subdivision(page, survey_no: str, wanted: str = "", dialogs: list | None = None,
                                survey_sel: str = "#surveyNo", subdiv_sel: str = "#subdivNo") -> str:
    """Type the survey number, leave the box (eservices loads the sub-division list on blur/change),
    wait for the list, then pick: the sub-division asked for -> '-' (no sub-division) -> the only one.
    If the survey has several sub-divisions and none was given, raise the list so the person can choose."""
    box = page.locator(survey_sel)
    box.fill("")
    box.fill(str(survey_no).strip())
    box.press("Tab")                                 # fires change/blur -> the portal loads #subdivNo
    sel = page.locator(subdiv_sel)
    opts = []
    for _ in range(30):                              # up to ~15 s
        page.wait_for_timeout(500)
        opts = [(v, t) for v, t in _options(sel) if (v or "").strip() and not re.search(r"select", t or "", re.I)]
        if opts:
            break
    seen = len(dialogs) if dialogs is not None else 0
    if not opts:
        msg = (dialogs[-1] if dialogs else "") or "no sub-divisions were listed"
        raise FetchError(f"eservices did not list any sub-division for survey {survey_no} ({msg}). "
                         f"Check the survey number.", 400)
    want = (wanted or "").strip()
    norm = lambda x: re.sub(r"\s+", "", (x or "")).upper()
    pick = None
    if want and want != "-":
        pick = next((v for v, t in opts if norm(v) == norm(want) or norm(t) == norm(want)), None)
        if not pick:
            raise FetchError(f"Sub-division '{want}' is not listed for survey {survey_no} on eservices. "
                             f"Listed: {', '.join(t.strip() for _, t in opts[:30])}", 400)
    if not pick:
        pick = next((v for v, t in opts if v.strip() == "-" or t.strip() == "-"), None)
    if not pick and len(opts) == 1:
        pick = opts[0][0]
    if not pick:
        raise FetchError(f"Survey {survey_no} has sub-divisions on eservices: "
                         f"{', '.join(t.strip() for _, t in opts[:30])}. Enter one in Sub-div and try again.", 400)
    sel.select_option(value=pick)
    page.wait_for_timeout(400)
    label = next((t for v, t in opts if v == pick), pick).strip()
    print(f"[eservices] survey {survey_no}: sub-division {label!r} chosen (listed: {len(opts)})", flush=True)
    if dialogs is not None and len(dialogs) > seen:
        raise FetchError(f"eservices says: {dialogs[-1]}", 400)
    return label
