"""A-Register extract (eservices.tn.gov.in → "View A-Register Extract - (Rural / Natham)").

The A-Register is the village's master land register. For each survey / sub-division it
says whether the land is private (ryotwari) or government (poramboke), and what kind
(temple / inam, tank / eri / kulam, natham, road, burial ground, wet / dry…).

The form is the same as View Patta in survey mode: district / taluk / village, Rural or
Natham, survey number, sub-division list (loads after the survey box loses focus),
mobile number → Get OTP → Confirm OTP → Submit. So the OTP and result reading reuse
view_patta_service; only the entry link and the land-type reading are new.
Nothing in view_patta_service is changed.
"""
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import eservices_shared, view_patta_service

ESERVICES_URL = view_patta_service.ESERVICES_URL
A_REGISTER_LINK_TEXT = "View A-Register Extract"
SURVEY_INPUT = "#surveyNo"
SUBDIV_SELECT = "#subdivNo"


def _on_dialog(state: dict, dialog) -> None:
    try:
        state.setdefault("dialogs", []).append(dialog.message)
        print(f"[a-register] portal dialog: {dialog.message!r}")
    finally:
        dialog.dismiss()


def _choose_land_type(page, natham: bool) -> None:
    """Rural / Natham radios. Rural is ticked by default (seen live); pick Natham by value or order."""
    radios = page.locator("input[type=radio][name*='land' i], #landtype")
    n = radios.count()
    if not n:
        return                                  # default (Rural) stays
    for i in range(n):
        v = (radios.nth(i).get_attribute("value") or "").lower()
        if (natham and v.startswith("n")) or (not natham and v.startswith("r")):
            radios.nth(i).check()
            return
    radios.nth(1 if natham and n > 1 else 0).check()


def start_search(state: dict, payload: dict) -> dict:
    for f in ("district", "taluk", "village", "survey_no"):
        if not payload.get(f):
            raise FetchError("district, taluk, village and survey_no are all required", 400)
    print(f"[a-register] start_search: {payload['district']!r} / {payload['taluk']!r} / {payload['village']!r} "
          f"survey {payload['survey_no']!r} sub-div {payload.get('sub_division')!r}")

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

    state.update(playwright=pw, browser=browser, context=context, page=page, captured=captured,
                 patta_no="", match_key=payload["survey_no"], dialogs=[])
    page.on("dialog", lambda d: _on_dialog(state, d))

    try:
        page.goto(ESERVICES_URL, timeout=60000)
        form_page = eservices_shared.open_form(context, page, A_REGISTER_LINK_TEXT)
        if form_page is not page:
            form_page.on("dialog", lambda d: _on_dialog(state, d))
        page = state["page"] = form_page
        try:
            eservices_shared.fill_location(page, payload)
        except PlaywrightTimeoutError:
            raise FetchError(f"Could not find {payload['district']} / {payload['taluk']} / {payload['village']} "
                             f"in the A-Register dropdowns.", 400)
        _choose_land_type(page, bool(payload.get("natham")))
        page.locator(SURVEY_INPUT).wait_for(state="visible", timeout=10000)
        state["dialogs"].clear()
        eservices_shared.fill_survey_and_subdivision(
            page, payload["survey_no"], payload.get("sub_division", ""), state["dialogs"],
            survey_sel=SURVEY_INPUT, subdiv_sel=SUBDIV_SELECT)
        if not payload.get("mobile_no"):
            return {"status": "filled"}
        state["otp_note"] = eservices_shared.send_otp(page, payload["mobile_no"], state["dialogs"])
    except FetchError:
        raise
    except Exception as e:
        path = eservices_shared.save_debug([page], "areg_fill_failed")
        raise FetchError(f"Failed while filling the A-Register form: {e} (debug: {path})", 500)
    return {"status": "otp_sent", **(state.get("otp_note") or {})}


def send_otp(state: dict, mobile_no: str) -> dict:
    return view_patta_service.send_otp(state, mobile_no)


def submit_otp(state: dict, sid: str, otp_text: str) -> dict:
    result = view_patta_service.submit_otp(state, sid, otp_text)     # Confirm OTP → Submit → read page
    if result.get("status") == "success":
        result["land"] = classify(result.get("raw_text", ""))
        print(f"[a-register] land reading: {result['land']['verdict']} flags={result['land']['flags']}")
    return result


def download_path(sid: str) -> str:
    return view_patta_service.download_path(sid)      # same folder; the session id keeps files apart


# ------------------------------------------------------------------ land-type reading
# Words seen in A-Register "classification / owner / remarks" columns. English words are
# for the English page or transliterated entries. Checked on whole text, so the result is a
# FLAG to confirm on the extract, not a legal finding.
FLAG_WORDS = {
    "temple": ["கோவில்", "கோயில்", "அருள்மிகு", "தேவஸ்தானம்", "தேவஸ்தான", "மடம்", "temple", "devasthanam", "koil", "kovil", "arulmigu", "mutt"],
    "water_body": ["ஏரி", "குளம்", "குட்டை", "கண்மாய்", "கண்மாய", "ஊருணி", "ஓடை", "வாய்க்கால்", "தாங்கல்", "நீர்நிலை", "ஆற்றுப்",
                   "eri", "kulam", "kuttai", "kanmoi", "kanmai", "oorani", "odai", "vaikkal", "thangal", "tank poramboke", "water body", "river"],
    "poramboke": ["புறம்போக்கு", "poramboke", "porambokku", "purambokku"],
    "government": ["அரசு நிலம்", "அரசு புறம்போக்கு", "அனாதீனம்", "அநாதீனம்", "government land", "anadheenam", "anatheenam"],
    "natham": ["நத்தம்", "natham"],
    "burial": ["மயானம்", "சுடுகாடு", "இடுகாடு", "burial", "mayanam", "cremation"],
    "road": ["சாலை புறம்போக்கு", "வண்டிப்பாதை", "பாதை புறம்போக்கு", "road poramboke", "cart track"],
    "inam": ["இனாம்", "inam"],
}
PRIVATE_WORDS = ["ரயத்துவாரி", "ரையத்துவாரி", "ryotwari", "rayatwari", "patta land"]
# The irrigation-source field ("பாசன ஆதாரம் – ஏரி") names the tank that WATERS the field, not
# the land itself, and the footer note mentions the portal. Cut both before looking for flags.
_IRRIGATION = re.compile(r"(பாசன\s*ஆதாரம்|source of irrigation|irrigation source)[^\n]*?(?=\s\d{1,2}\s*\.|\n|$)", re.I)
_FOOTER = re.compile(r"(மேற்கண்ட\s*தகவல்|the above information|computer[- ]generated).*", re.I | re.S)   # disclaimer only; field 8 "குறிப்பு" (remarks) is kept
RESTRICTED = ("temple", "water_body", "poramboke", "government", "burial", "road")


def _has(low: str, word: str) -> bool:
    """Tamil words: plain substring (suffixes are glued on). English: whole word only, so 'inam' doesn't hit 'Dinamani'."""
    w = word.lower()
    if re.search(r"[a-z]", w):
        return re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", low) is not None
    return w in low


def classify(text: str) -> dict:
    body = _FOOTER.sub(" ", text or "")
    body = _IRRIGATION.sub(" ", body)
    low = " " + re.sub(r"\s+", " ", body).lower() + " "
    hits = {k: sorted({w for w in words if _has(low, w)}) for k, words in FLAG_WORDS.items()}
    flags = [k for k, v in hits.items() if v]
    private = any(_has(low, w) for w in PRIVATE_WORDS)
    restricted = [f for f in flags if f in RESTRICTED]
    if restricted:
        verdict = "restricted"
    elif private:
        verdict = "private"
    elif flags:
        verdict = "check"          # natham / inam only – usually fine, but worth a look
    else:
        verdict = "unknown"
    labels = {"temple": "Temple / religious institution land", "water_body": "Water body (eri / kulam / channel)",
              "poramboke": "Poramboke (government common land)", "government": "Government land",
              "natham": "Natham (village site)", "burial": "Burial / cremation ground",
              "road": "Road / pathway poramboke", "inam": "Inam land (check grant terms)"}
    return {"verdict": verdict, "private": private, "flags": flags,
            "labels": [labels[f] for f in flags], "words": {k: v for k, v in hits.items() if v}}