"""choose_option: select a dropdown entry by value, variant, label or fuzzy name."""
from core.errors import FetchError

from .name_key import _name_key
from .options import _options


def choose_option(select_locator, value: str, label: str, what: str) -> None:
    """Select by the harvested value; fall back to '14' ~ '14/Y' style variants, then to the label."""
    opts = _options(select_locator)
    values = [v for v, _ in opts]
    if value in values:
        select_locator.select_option(value=value); return
    base = value.split("/")[0].lstrip("0")          # "2" ~ "02", "14" ~ "14/Y"
    for v in values:
        if v and base and v.split("/")[0].lstrip("0") == base:
            select_locator.select_option(value=v); return
    if label:
        for v, t in opts:
            if v and t.strip().lower() == label.strip().lower():
                select_locator.select_option(value=v); return
        for v, t in opts:
            if v and label.strip().lower() in t.strip().lower():
                select_locator.select_option(value=v); return
    if label:   # spelling differs between TNGIS and eservices (Vilathuppatti / Vilathuppatty)
        import difflib
        keys = {_name_key(t): v for v, t in opts if v}
        hit = difflib.get_close_matches(_name_key(label), list(keys), n=1, cutoff=0.8)
        if hit:
            select_locator.select_option(value=keys[hit[0]]); return
    sample = ", ".join(f"{v}={t}" for v, t in opts[:8])
    raise FetchError(f"{what} '{label or value}' (code {value}) is not in the portal's list now. "
                     f"Portal shows: {sample} …", 400)
