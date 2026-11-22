"""TSLR extract – Town Survey Land Register (urban land: Chennai and other towns).

eservices.tn.gov.in → "TSLR Extract". The form is a chain of dropdowns:
  District → Taluk → Town (#villageCode) → Ward (#wardNo) → Block (#blockCode)
  → Town survey number (#surveyNo) → Sub-division (#subdivNo) → mobile → Get OTP
(ids from the original userfetch/services/tslr_service.py, which worked live for one place.)

The map does not know ward and block for urban plots, so this fills what it can and,
when a value is missing or not in the portal's list, stops and returns that list
({"status": "choose", "field": ..., "options": [...]}) for the person to pick from.
/choose continues from there on the same open form. The OTP and result reading
reuse view_patta_service, and the result is read for owner and land type like the
Patta and A-Register.
"""
import re

from playwright.sync_api import sync_playwright

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import a_register_service, eservices_shared, uploads, view_patta_service

TSLR_LINK_TEXT = "TSLR Extract"

# (payload key, selector, what to call it, code key used only for district / taluk)
CHAIN = (
    ("district", "#districtCode", "District", "district_code"),
    ("taluk", "#talukCode", "Taluk", "taluk_code"),
    ("town", "#villageCode", "Town", ""),           # map village codes are rural codes – never used for towns
    ("ward_no", "#wardNo", "Ward", ""),
    ("block_no", "#blockCode", "Block", ""),
    ("survey_no", "#surveyNo", "Town survey number", ""),
    ("subdiv_no", "#subdivNo", "Sub-division", ""),
)


def _on_dialog(state: dict, dialog) -> None:
    try:
        state.setdefault("dialogs", []).append(dialog.message)
        print(f"[tslr] portal dialog: {dialog.message!r}")
    finally:
        dialog.dismiss()


def _real_options(loc) -> list[dict]:
    return [{"value": v, "label": t} for v, t in eservices_shared._options(loc)
            if (v or "").strip() and v.strip() != "0" and not re.search(r"select", t or "", re.I)]


def _advance(state: dict) -> dict:
    """Pick each dropdown in turn from state['want']; stop at the first one we can't decide."""
    page, want = state["page"], state["want"]
    for key, sel, what, code_key in CHAIN:
        if key in state["done"]:
            continue
        loc = page.locator(sel)
        is_select = (loc.evaluate("el => el.tagName") or "").upper() == "SELECT"
        if not is_select:                               # survey typed into a box (like the Patta form)
            if key == "survey_no":
                if not want.get("survey_no"):
                    return {"status": "need", "field": key, "label": what}
                eservices_shared.fill_survey_and_subdivision(
                    page, want["survey_no"], want.get("subdiv_no", ""), state["dialogs"],
                    survey_sel=sel, subdiv_sel="#subdivNo")
                state["done"].update({"survey_no", "subdiv_no"})
                continue
            raise FetchError(f"The TSLR form's {what} field is not a dropdown any more (site changed?).", 502)
        eservices_shared.wait_for_options(page, loc, what.lower())
        opts = _real_options(loc)
        wanted, code = str(want.get(key) or "").strip(), str(want.get(code_key) or "") if code_key else ""
        try:
            if wanted or code:
                eservices_shared.choose_option(loc, code, wanted, what.lower())
            elif len(opts) == 1:
                loc.select_option(value=opts[0]["value"])
            elif key == "subdiv_no" and any(o["label"].strip() == "-" for o in opts):
                loc.select_option(label="-")
            else:
                raise FetchError("pick one", 400)
        except FetchError:
            print(f"[tslr] {what}: {wanted or '(none given)'} not decided - asking ({len(opts)} options)")
            return {"status": "choose", "field": key, "label": what, "options": opts[:400],
                    "given": wanted}
        picked = loc.input_value()
        state["picked"][key] = next((o["label"] for o in opts if o["value"] == picked), picked)
        state["done"].add(key)
        print(f"[tslr] {what}: {state['picked'][key]!r}")
        page.wait_for_timeout(300)                      # let the next list start loading
    if want.get("mobile_no"):
        note = eservices_shared.send_otp(page, want["mobile_no"], state["dialogs"])
        return {"status": "otp_sent", "picked": state["picked"], **note}
    return {"status": "filled", "picked": state["picked"]}


def start_search(state: dict, payload: dict) -> dict:
    if not payload.get("district"):
        raise FetchError("district is required", 400)
    captured: dict = {}
    try:
        pw = sync_playwright().start()
        browser = eservices_shared.launch_browser(pw, PLAYWRIGHT_HEADLESS)
        context = browser.new_context(ignore_https_errors=ESERVICES_IGNORE_TLS)
        eservices_shared.be_gentle(context)
        context.on("response", lambda r: view_patta_service._capture_result_asset(captured, r))
        page = context.new_page()
    except Exception as e:
        raise FetchError(f"Could not launch browser: {e}", 500)
    want = {k: str(v).strip() for k, v in payload.items() if v not in (None, "")}
    state.update(playwright=pw, browser=browser, context=context, page=page, captured=captured,
                 dialogs=[], want=want, done=set(), picked={},
                 patta_no="", match_key=want.get("survey_no", ""))
    page.on("dialog", lambda d: _on_dialog(state, d))
    print(f"[tslr] start: {want.get('district')} / {want.get('taluk')} / town {want.get('town')!r} "
          f"ward {want.get('ward_no')!r} block {want.get('block_no')!r} survey {want.get('survey_no')!r}")
    try:
        page.goto(view_patta_service.ESERVICES_URL, timeout=60000)
        form = eservices_shared.open_form(context, page, TSLR_LINK_TEXT)
        if form is not page:
            form.on("dialog", lambda d: _on_dialog(state, d))
        state["page"] = form
        return _advance(state)
    except FetchError:
        raise
    except Exception as e:
        path = eservices_shared.save_debug([state["page"]], "tslr_fill_failed")
        raise FetchError(f"Failed while filling the TSLR form: {e} (debug: {path})", 500)


def choose(state: dict, field: str, value: str) -> dict:
    """The person picked a value from a list we returned; carry on down the chain."""
    if field not in {k for k, *_ in CHAIN} and field != "mobile_no":
        raise FetchError(f"unknown field {field}", 400)
    state["want"][field] = value
    if field == "survey_no":
        state["match_key"] = value
    try:
        return _advance(state)
    except FetchError:
        raise
    except Exception as e:
        path = eservices_shared.save_debug([state["page"]], "tslr_choose_failed")
        raise FetchError(f"Failed while filling the TSLR form: {e} (debug: {path})", 500)


def send_otp(state: dict, mobile_no: str) -> dict:
    state["want"]["mobile_no"] = mobile_no
    return view_patta_service.send_otp(state, mobile_no)


def submit_otp(state: dict, sid: str, otp_text: str) -> dict:
    result = view_patta_service.submit_otp(state, sid, otp_text)     # Confirm OTP → Submit → read page/PDF
    if result.get("status") == "success":
        raw = result.get("raw_text", "")
        result["picked"] = state.get("picked", {})
        try:
            result["summary"] = uploads.patta_summary(raw, result.get("rows") or [])   # owner(s)
        except Exception as e:  # noqa: BLE001
            print(f"[tslr] owner reading failed (record still shown): {e}")
        result["land"] = a_register_service.classify(raw)                            # govt / temple / water body
        print(f"[tslr] land reading: {result['land']['verdict']} flags={result['land']['flags']}")
    return result


def download_path(sid: str) -> str:
    return view_patta_service.download_path(sid)