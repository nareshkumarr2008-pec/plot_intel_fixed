from ..portal_selectors import ADD_BUTTON, SUBDIVISION_NO_INPUT, SURVEY_NO_INPUT
from ..result.read_availability_popup import _read_availability_popup
from .parent_subdivisions import _parent_subdivisions


def _label(survey_no: str, sub: str) -> str:
    return f"{survey_no}/{sub}" if sub else survey_no


def _add_row(page, survey_no: str, sub: str) -> bool:
    """One more survey row of the search (Survey No., Subdivision No., Add); False if the form refused it."""
    try:
        page.locator(SURVEY_NO_INPUT).fill(survey_no, timeout=3000)
        page.locator(SUBDIVISION_NO_INPUT).fill(sub, timeout=3000)
        page.locator(ADD_BUTTON).click(timeout=3000)
    except Exception as e:
        print(f"[ec] could not add survey {_label(survey_no, sub)}: {e}", flush=True)
        return False
    page.wait_for_timeout(800)
    _read_availability_popup(page)
    return True


def _add_parent_surveys(page, survey_no: str, sub_division: str, skip: set | None = None) -> list[str]:
    """Add each parent survey as another row of the same search; returns the rows added.

    Deeds registered before a sub-division recite the parent number (148/1, not 148/1A), and the form
    searches all added rows behind one captcha. Labels in `skip` (rows already in the search) are not added
    again; the rows added here are put into it."""
    skip = set() if skip is None else skip
    added = []
    for sub in _parent_subdivisions(sub_division):
        label = _label(survey_no, sub)
        if label.upper() in skip:
            continue
        if not _add_row(page, survey_no, sub):
            break
        skip.add(label.upper())
        added.append(label)
    return added


def _add_other_surveys(page, others: list[dict], with_parents: bool, rows: set) -> tuple[list[str], list[str]]:
    """The other surveys of a joint EC (same village, same captcha), each with its parents when asked.

    `rows` holds the labels already in the search. Returns (surveys added, parent rows added)."""
    added, parents = [], []
    for o in others:
        survey_no = str(o.get("survey_no") or "").strip()
        sub = str(o.get("sub_division") or "").strip()
        label = _label(survey_no, sub)
        if not survey_no or label.upper() in rows:
            continue
        if not _add_row(page, survey_no, sub):
            break
        rows.add(label.upper())
        added.append(label)
        if with_parents:
            parents += _add_parent_surveys(page, survey_no, sub, rows)
    return added, parents
