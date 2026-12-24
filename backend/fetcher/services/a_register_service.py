"""A-Register extract (eservices.tn.gov.in → "View A-Register Extract - (Rural / Natham)").

The village's master land register: for each survey / sub-division, whether the land is private
(ryotwari) or government (poramboke), and what kind (temple / inam, water body, natham, road, burial
ground). The form works like View Patta in survey mode, so the OTP and result reading reuse
view_patta_service.
"""
import re

from core.errors import FetchError
from services import eservices_shared, view_patta_service

ESERVICES_URL = view_patta_service.ESERVICES_URL
A_REGISTER_LINK_TEXT = "View A-Register Extract"
SURVEY_INPUT = "#surveyno, #surveyNo"
SUBDIV_SELECT = "#subdvnno, #subdivNo"

send_otp = view_patta_service.send_otp


def _choose_land_type(page, natham: bool) -> None:
    """Tick Rural (#landtypeR) or Natham (#landtypeN), falling back to #landtype."""
    target = page.locator("#landtypeN" if natham else "#landtypeR")
    if target.count():
        target.first.check()
        return
    radios = page.locator("input[type=radio][name*='land' i], #landtype")
    n = radios.count()
    if not n:
        return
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
    state.update(
        captured=captured,
        patta_no="",
        match_key=payload["survey_no"],
        dialogs=[],
        district=payload.get("district", ""),
        taluk=payload.get("taluk", ""),
        village=payload.get("village", ""),
        survey_no=payload["survey_no"],
        sub_division=payload.get("sub_division", ""),
        search_by="survey",
        areg_survey=(payload["survey_no"], payload.get("sub_division", "")),
    )
    try:
        page = eservices_shared.open_eservices_form(state, A_REGISTER_LINK_TEXT, "a-register",
                                                    lambda r: view_patta_service._capture_result_asset(captured, r))
        view_patta_service.fill_place(page, payload)
        _choose_land_type(page, bool(payload.get("natham")))
        page.locator(SURVEY_INPUT).first.wait_for(state="visible", timeout=10000)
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
        path = eservices_shared.save_debug([state["page"]] if state.get("page") else [], "areg_fill_failed")
        raise FetchError(f"eservices.tn.gov.in: could not fill the A-Register form: {e} (debug: {path})", 500)
    return {"status": "otp_sent", **(state.get("otp_note") or {})}


def submit_otp(state: dict, sid: str, otp_text: str) -> dict:
    result = view_patta_service.submit_otp(
        state, sid, otp_text, record_label="A-Register", pdf_title="A-Register Extract"
    )
    if result.get("status") == "success":
        _read_land(state, result)
    return result


def submit_captcha(state: dict, sid: str, captcha_text: str) -> dict:
    result = view_patta_service.submit_captcha(
        state, sid, captcha_text, record_label="A-Register", pdf_title="A-Register Extract"
    )
    if result.get("status") == "success":
        _read_land(state, result)
    return result


def _read_land(state: dict, result: dict) -> None:
    """The land reading of a found extract, with the old survey number when the extract labels one."""
    result["land"] = classify(result.get("raw_text", ""))
    survey, sub = state.get("areg_survey") or ("", "")
    old = old_survey(result.get("fields") or {}, result.get("rows") or [], result.get("raw_text", ""), survey, sub)
    if old:
        result["land"]["old_survey"] = old
    print(f"[a-register] land reading: {result['land']['verdict']} flags={result['land']['flags']} old survey={old!r}")


def download_path(sid: str) -> str:
    return view_patta_service.download_path(sid)


def verify_download_sha256(sid: str) -> str:
    return view_patta_service.verify_download_sha256(sid)


# Words seen in A-Register classification, owner and remarks columns. They are matched on the whole
# text, so a hit is a flag to confirm on the extract, not a legal finding.
FLAG_WORDS = {
    "temple": ["கோவில்", "கோயில்", "அருள்மிகு", "தேவஸ்தானம்", "தேவஸ்தான", "மடம்", "temple", "devasthanam", "koil", "kovil", "arulmigu", "mutt"],
    "water_body": ["ஏரி", "குளம்", "குட்டை", "கண்மாய்", "கண்மாய", "ஊருணி", "ஓடை", "வாய்க்கால்", "தாங்கல்", "நீர்நிலை", "ஆற்றுப்",
                   "eri", "kulam", "kuttai", "kanmoi", "kanmai", "oorani", "odai", "vaikkal", "thangal", "tank poramboke", "water body", "river"],
    "poramboke": ["புறம்போக்கு", "poramboke", "porambokku", "purambokku"],
    "government": ["அரசு நிலம்", "அரசு புறம்போக்கு", "அரசு", "அனாதீனம்", "அநாதீனம்", "government land", "government", "anadheenam", "anatheenam"],
    "natham": ["நத்தம்", "natham"],
    "burial": ["மயானம்", "சுடுகாடு", "இடுகாடு", "burial", "mayanam", "cremation"],
    "road": ["சாலை புறம்போக்கு", "வண்டிப்பாதை", "பாதை புறம்போக்கு", "road poramboke", "cart track"],
    "inam": ["இனாம்", "inam"],
}
PRIVATE_WORDS = ["ரயத்துவாரி", "ரையத்துவாரி", "தனியார்", "பட்டா நிலம்", "ryotwari", "rayatwari", "rayathuvari", "patta land", "private"]
# The irrigation-source field names the tank that waters the field, not the land itself; cut it and the footer.
_IRRIGATION = re.compile(r"(பாசன\s*ஆதாரம்|source of irrigation|irrigation source)[^\n]*?(?=\s\d{1,2}\s*\.|\n|$)", re.I)
_FOOTER = re.compile(r"(மேற்கண்ட\s*தகவல்|the above information|computer[- ]generated).*", re.I | re.S)
RESTRICTED = ("temple", "water_body", "poramboke", "government", "burial", "road")
LABELS = {"temple": "Temple / religious institution land", "water_body": "Water body (eri / kulam / channel)",
          "poramboke": "Poramboke (government common land)", "government": "Government land",
          "natham": "Natham (village site)", "burial": "Burial / cremation ground",
          "road": "Road / pathway poramboke", "inam": "Inam land (check grant terms)"}


def _has(low: str, word: str) -> bool:
    """Tamil words: plain substring (suffixes are glued on). English: whole word only, so 'inam' doesn't hit 'Dinamani'."""
    w = word.lower()
    if re.search(r"[a-z]", w):
        return re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", low) is not None
    return w in low


def classify(text: str) -> dict:
    """Land-type flags and a verdict (restricted / private / check / unknown) from a land record's text."""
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
        verdict = "check"          # natham or inam only
    else:
        verdict = "unknown"
    return {"verdict": verdict, "private": private, "flags": flags,
            "labels": [LABELS[f] for f in flags], "words": {k: v for k, v in hits.items() if v}}


_EMPTY_VALS = {"", "-", "--", "---", "nil", "null", "none", "n/a", "na", "no"}
_POS_VALS = {"yes", "y", "true", "1"}
_PORAMBOKE_KEY = re.compile(r"poramboke|புறம்போக்கு", re.I)
_PATTA_KEY = re.compile(r"^patta\s*(no|number)?$|பட்டா\s*(எண்)?", re.I)
_GOVT_PRI_KEY = re.compile(r"govt|government|land\s*type$|landtype|classification|tenure|வகை", re.I)
_EXCLUDED_SCAN_KEY = re.compile(
    r"poramboke|புறம்போக்கு|irrigation|irr\s*source|பாசன|district|taluk|village|survey|subdiv|ulpin|lgd|form\d*no|remarks?|part\s*ind|dept\s*name|patta|பட்டா",
    re.I,
)


def _is_empty_val(v) -> bool:
    return re.sub(r"\s+", " ", str(v or "")).strip().lower() in _EMPTY_VALS


def classify_land_details(rows: list, fields: dict | None = None, raw_text: str = "") -> dict | None:
    """Classify structured GI Viewer A-Register rows/fields without misreading empty labels like 'Poramboke: -'."""
    kv: dict[str, str] = {}
    for k, v in (fields or {}).items():
        if k is not None and str(k).strip():
            kv[str(k).strip()] = str(v or "").strip()
    for r in rows or []:
        if isinstance(r, list) and len(r) >= 2 and str(r[0] or "").strip():
            k = str(r[0]).strip()
            if k.lower() != "field":
                kv.setdefault(k, str(r[1] or "").strip())

    if not kv and not (raw_text or "").strip():
        return None
    if not kv:
        return classify(raw_text)

    # Scan only safe value strings (never label names like 'Poramboke' when value is '-').
    value_parts = []
    poramboke_text = ""
    poramboke_desc = ""
    poramboke_positive = False
    patta_no = ""
    land_type_en = ""
    land_type_ta = ""
    land_type = ""

    for k, v in kv.items():
        kl = k.lower()
        vl = v.strip().lower()
        if kl in ("land type eng", "landtypeeng"):
            land_type_en = "" if _is_empty_val(v) else v
        elif kl in ("land type tamil", "landtypetamil"):
            land_type_ta = "" if _is_empty_val(v) else v
        elif kl in ("land type", "landtype"):
            land_type = "" if _is_empty_val(v) else v
        elif _PATTA_KEY.search(k):
            if not _is_empty_val(v) and v != "0":
                patta_no = v

        if _PORAMBOKE_KEY.search(k):
            if kl in ("poramboke", "புறம்போக்கு"):
                poramboke_text = v
            else:
                poramboke_desc = v
            if not _is_empty_val(v):
                if vl in _POS_VALS or "poramboke" in vl or "புறம்போக்கு" in v:
                    poramboke_positive = True
                elif kl != "poramboke":
                    # Non-empty Poramboke Desc carries actual poramboke description
                    poramboke_positive = True
                value_parts.append(v)
            continue

        if _EXCLUDED_SCAN_KEY.search(k):
            # Only scan Govt/Private/Classification keys if matched below
            if not _GOVT_PRI_KEY.search(k):
                continue
        if not _is_empty_val(v):
            value_parts.append(v)

    base = classify(" ".join(value_parts))
    flags = list(base["flags"])
    words = dict(base["words"])
    if poramboke_positive and "poramboke" not in flags:
        flags.append("poramboke")
        words["poramboke"] = [p for p in (poramboke_text, poramboke_desc) if not _is_empty_val(p)] or ["Yes"]

    restricted = [f for f in flags if f in RESTRICTED]
    # Strict rule: never infer private ownership merely from a Patta number or owner table.
    private = bool(base["private"] and not restricted)

    if restricted:
        verdict = "restricted"
    elif private:
        verdict = "private"
    elif flags:
        verdict = "check"
    else:
        verdict = "unknown"

    lt_combined = " / ".join(x for x in (land_type_en, land_type_ta) if x)
    tenure_disp = land_type
    if verdict == "restricted":
        cls_label = ", ".join(LABELS[f] for f in restricted)
        if tenure_disp and tenure_disp.lower() not in cls_label.lower():
            cls_label = f"{cls_label} · {tenure_disp}"
        if lt_combined:
            cls_label = f"{cls_label} · {lt_combined}"
    elif verdict == "private":
        parts = ["Private / Patta land"]
        if tenure_disp:
            parts.append(tenure_disp)
        if lt_combined:
            parts.append(lt_combined)
        cls_label = " · ".join(parts)
    elif verdict == "check":
        cls_label = ", ".join(LABELS[f] for f in flags)
        if lt_combined:
            cls_label = f"{cls_label} · {lt_combined}"
    elif lt_combined:
        cls_label = f"Classification unavailable ({lt_combined} recorded; tenure not specified)"
    else:
        cls_label = "Classification unavailable"

    ext_hect = next((kv[k] for k in kv if k.lower() in ("ext hect", "exthect") and not _is_empty_val(kv[k])), "")
    ext_ares = next((kv[k] for k in kv if k.lower() in ("ext ares", "extares") and not _is_empty_val(kv[k])), "")
    extent_parts = []
    if ext_hect:
        extent_parts.append(f"{ext_hect} Hect")
    if ext_ares:
        extent_parts.append(f"{ext_ares} Ares")

    return {
        "verdict": verdict,
        "private": private,
        "flags": flags,
        "labels": [LABELS[f] for f in flags],
        "words": words,
        "patta_no": patta_no,
        "tenure": tenure_disp,
        "land_type": lt_combined or tenure_disp,
        "land_type_en": land_type_en,
        "land_type_ta": land_type_ta,
        "poramboke": poramboke_text,
        "poramboke_desc": poramboke_desc,
        "extent": " ".join(extent_parts),
        "classification_label": cls_label,
    }


# The A-Register gives the survey number from before the resurvey ("பழைய புல எண்", old S.No.), which old deeds
# use. It is read only from a cell or field labelled that way; an unlabelled number is never taken for it.
OLD_LABEL = re.compile(r"பழைய\s*(புல|சர்வே)\s*(எண்|என்)|\bold\s*(s\.?\s*no|survey\s*(no|number))|\bo\.?\s*s\.?\s*no\b", re.I)
SURVEY_VALUE = re.compile(r"^\d{1,4}(?:\s*[/-]\s*[0-9A-Za-z]{1,6}){0,3}$")


def _survey_value(v) -> str:
    t = re.sub(r"\s+", " ", str(v or "")).strip(" :-")
    return re.sub(r"\s*([/-])\s*", r"\1", t) if SURVEY_VALUE.match(t) else ""


def _row_is(row: list, survey: str, sub: str) -> bool:
    cells = [str(c or "").strip() for c in row]
    if not survey or survey not in cells and not any(c.startswith(survey + "/") for c in cells):
        return False
    return not sub or sub in cells or any(c == f"{survey}/{sub}" for c in cells)


def old_survey(fields: dict, rows: list, raw_text: str, survey: str = "", sub: str = "") -> str:
    """The old survey number on an A-Register extract, or "" when it is not labelled."""
    for k, v in (fields or {}).items():
        if OLD_LABEL.search(str(k)) and _survey_value(v):
            return _survey_value(v)
    table = [r for r in (rows or []) if isinstance(r, list)]
    for i, head in enumerate(table):
        cols = [j for j, c in enumerate(head) if OLD_LABEL.search(str(c or ""))]
        if not cols:
            continue
        body = [r for r in table[i + 1:] if len(r) == len(head)]
        mine = [r for r in body if _row_is(r, survey, sub)] or (body if len(body) == 1 else [])
        for r in mine:
            v = _survey_value(r[cols[0]])
            if v:
                return v
    m = re.search("(?:" + OLD_LABEL.pattern + ")" + r"[^\S\n]*[:.\-]?[^\S\n]*(\d{1,4}(?:[^\S\n]*/[^\S\n]*[0-9A-Za-z]{1,6}){0,3})(?![0-9A-Za-z.])", raw_text or "", re.I)
    return _survey_value(m.group(m.lastindex)) if m else ""
