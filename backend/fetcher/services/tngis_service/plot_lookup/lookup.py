import time

from core.errors import FetchError
from services import a_register_service

from ..browser.debug import _debug
from ..browser.ensure_browser import _ensure_browser
from ..facilities.read_facilities import _read_facilities
from ..files.status_info import _status
from ..login.login_form_open import _login_form_open
from ..login.session_lost import _session_lost
from ..parse.parse_info import _parse_info
from ..state import S
from ..viewer.close_popups import _close_popups
from ..viewer.map_ready import _map_ready
from ..viewer.open_viewer import _open_viewer
from .open_parcel import _open_parcel
from .read_fmb import _read_fmb
from .read_gvalue import _read_gvalue
from .read_patta import _read_patta
from .set_location import _set_location


def lookup(payload):
    if not S["logged_in"]:
        return {"status": "need_login", **_status()}
    page = _ensure_browser()
    S["captured"].clear()
    lat, lon = payload.get("lat"), payload.get("lon")
    print(f"[tngis] lookup survey {payload.get('survey_no')!r} at {lat},{lon}", flush=True)
    _set_location(page, lat, lon)
    _open_viewer(page)
    if _session_lost(page):
        S["logged_in"] = False
        return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again (one captcha).", **_status()}

    _close_popups(page)                                 # previous plot's box / panels

    # 1) Land Parcel Information
    info_text = _open_parcel(page, lat, lon)
    if not info_text:
        if _login_form_open(page):
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer is asking to log in again.", **_status()}
        why = "the GI Viewer map was not found on the page" if not _map_ready(page) else "no 'Land Parcel Information' box appeared after clicking the plot"
        raise FetchError(f"Could not open this plot in the GI Viewer ({why}). Debug screenshot: {_debug('no_parcel_popup')}", 502)
    info = _parse_info(info_text)
    want = str(payload.get("survey_no") or "").strip().upper()
    if want and info.get("survey") and info["survey"].upper().split("/")[0] != want.split("/")[0]:
        print(f"[tngis] clicked parcel is survey {info.get('survey')!r}, expected {want!r}", flush=True)
        info["survey_mismatch"] = True

    out = {"status": "success", "info": info, "source": "TNGIS Tamil Nilam – GI Viewer", "when": time.time()}

    # 2) Patta: Ownership Details / Land Details / Patta View
    _read_patta(page, out)

    # 3) FMB
    _read_fmb(page, out)
    # 4) Guideline value
    _read_gvalue(page, out)

    # 5) N-Facility: nearest government facilities in every category
    try:
        out["facilities"] = _read_facilities(page)
    except Exception as e:  # noqa: BLE001
        out["facilities_error"] = f"N-Facility could not be read: {e}"
        print(f"[tngis] N-Facility failed: {e}", flush=True)

    joined = " ".join([out.get("land_details_text", ""), " ".join(" ".join(r) for r in out.get("land_details_rows", []))])
    out["land"] = a_register_service.classify(joined)     # temple / poramboke / water body words, if Land Details shows them
    print(f"[tngis] ULPIN {info.get('ulpin')!r} survey {info.get('survey')}/{info.get('subdiv')} · "
          f"owners {len(out.get('owners', []))} · fmb {'yes' if out.get('fmb') else 'no'}", flush=True)
    return out
