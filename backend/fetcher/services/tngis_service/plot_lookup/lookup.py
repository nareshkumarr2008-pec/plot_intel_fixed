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
from .filter_lookup import _open_via_filter
from .open_parcel import _open_parcel
from .read_fmb import _read_fmb
from .read_gvalue import _read_gvalue
from .read_patta import _portal_alert_message, _read_patta
from .set_location import _set_location


def _laps(t0: float):
    """lap(name) prints the time of each lookup step, to see which one is slow."""
    last = [t0]

    def lap(name: str) -> None:
        now = time.time()
        print(f"[tngis] {name}: {now - last[0]:.1f} s (total {now - t0:.1f} s)", flush=True)
        last[0] = now
    return lap


def lookup(payload: dict) -> dict:
    """Parcel information, Patta, FMB, guideline value and nearby facilities for one plot from the GI Viewer."""
    if not S["logged_in"]:
        return {"status": "need_login", **_status()}
    page = _ensure_browser()
    S["captured"].clear()
    S["last_used"] = t0 = time.time()
    lat, lon = payload.get("lat"), payload.get("lon")
    print(f"[tngis] lookup survey {payload.get('survey_no')!r} at {lat},{lon}", flush=True)
    _set_location(page, lat, lon)
    _open_viewer(page)
    if _session_lost(page):
        S["logged_in"] = False
        return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again (one captcha).", **_status()}

    _close_popups(page)

    if payload.get("directory_only") or lat is None or lon is None:
        info_text = _open_via_filter(page, payload)
        if not info_text:
            if _login_form_open(page):
                S["logged_in"] = False
                return {"status": "need_login", "message": "The GI Viewer is asking to log in again.", **_status()}
            alert_msg = _portal_alert_message(page)
            if alert_msg:
                raise FetchError(alert_msg, 404)
            sv = str(payload.get("survey_no") or "").strip() or "?"
            vil = str(payload.get("village") or "this area").strip()
            raise FetchError(
                f"Survey {sv!r} in {vil} was not found in the GI Viewer rural lookup "
                f"(urban / town-survey areas may need TSLR or eservices.tn.gov.in).",
                404,
            )
    else:
        info_text = _open_parcel(page, lat, lon)
        if not info_text:
            if _login_form_open(page):
                S["logged_in"] = False
                return {"status": "need_login", "message": "The GI Viewer is asking to log in again.", **_status()}
            alert_msg = _portal_alert_message(page)
            if alert_msg:
                raise FetchError(alert_msg, 404)
            why = "the GI Viewer map was not found on the page" if not _map_ready(page) else "no 'Land Parcel Information' box appeared after clicking the plot"
            raise FetchError(f"Could not open this plot in the GI Viewer ({why}). Debug screenshot: {_debug('no_parcel_popup')}", 502)
    info = _parse_info(info_text)
    want = str(payload.get("survey_no") or "").strip().upper()
    if want and info.get("survey") and info["survey"].upper().split("/")[0] != want.split("/")[0]:
        print(f"[tngis] clicked parcel is survey {info.get('survey')!r}, expected {want!r}", flush=True)
        info["survey_mismatch"] = True

    out = {"status": "success", "info": info, "record_kind": str(payload.get("record_kind") or "").strip().lower(),
           "source": "TNGIS Tamil Nilam – GI Viewer", "when": time.time()}
    if info.get("survey_mismatch"):
        msg = f"The GI Viewer opened survey {info.get('survey')!r} instead of {want!r}; skipped extracting the wrong plot's documents."
        out["patta_error"] = msg
        out["guideline_error"] = msg
        return out

    lap = _laps(t0)
    lap("parcel")
    record_kind = out["record_kind"]
    is_patta = record_kind in ("", "patta")
    is_fmb = record_kind in ("", "fmb")
    is_areg = record_kind == "areg"
    if is_patta or is_areg:
        _read_patta(page, out,
                    fetch_ownership=is_patta,
                    fetch_land_details=is_patta or is_areg,
                    fetch_patta_pdf=is_patta)
        lap("patta")
        if out.get("patta_error") and _login_form_open(page):
            # a kept (restored) login can open the map but not the records: ask for the captcha again
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer is asking to log in again.", **_status()}
    if is_fmb:
        _read_fmb(page, out)
        lap("fmb")
    if record_kind == "":
        _read_gvalue(page, out)
        lap("g-value")
        try:
            out["facilities"] = _read_facilities(page)
        except Exception as e:  # noqa: BLE001
            out["facilities_error"] = f"The GI Viewer's N-Facility list could not be read: {e}"
            print(f"[tngis] N-Facility failed: {e}", flush=True)
        lap("facilities")
    S["last_used"] = time.time()

    joined = " ".join([out.get("land_details_text", ""), " ".join(" ".join(r) for r in out.get("land_details_rows", []))])
    if is_patta or is_areg:
        out["land"] = (
            a_register_service.classify_land_details(out.get("land_details_rows") or [], raw_text=joined)
            or a_register_service.classify(joined)
        )
    else:
        out["land"] = None
    out["record_kind"] = record_kind or "combined"
    print(f"[tngis] ULPIN {info.get('ulpin')!r} survey {info.get('survey')}/{info.get('subdiv')} · "
          f"owners {len(out.get('owners', []))} · fmb {'yes' if out.get('fmb') else 'no'}", flush=True)
    return out
