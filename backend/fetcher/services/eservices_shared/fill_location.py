"""fill_location: pick district, taluk and village on the eservices form."""
from .choose_option import choose_option
from .wait_for_options import wait_for_options


def fill_location(page, payload: dict) -> None:
    """Open the real dropdowns on the eservices form and pick district, taluk and
    village - by the revenue code the map already knows, else by name.
    No separate village-list fetch is needed."""
    picks = (("#districtCode", "district_code", "district", "district"),
             ("#talukCode", "taluk_code", "taluk", "taluk"),
             ("#villageCode", "village_code", "village", "village"))
    # wait_for_options clicks the lists open and reloads the form once if districts stay empty.
    for sel, code_key, label_key, what in picks:
        loc = page.locator(sel)
        wait_for_options(page, loc, what)
        choose_option(loc, str(payload.get(code_key) or ""), payload.get(label_key) or "", what)
        print(f"[eservices] {what}: picked {loc.input_value()!r} for "
              f"{payload.get(label_key)!r} ({payload.get(code_key)})", flush=True)
