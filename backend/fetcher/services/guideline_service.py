"""Guideline value from tnreginet.gov.in (Registration Department); no captcha or login.

The "Survey Number" tab takes #districtList, #SROList, #villageList and #surveyName and answers with a
table headed "Guideline Value": [Sl, Survey/Sub-div, value (British units), value (metric),
classification, effective from]. District, SRO and village are the Registration Department's names,
from the EC step when it ran, else from the EC village index.
The search runs with plain HTTP requests (guideline_http.py, cached); this browser flow is the fallback.
"""
import difflib
import json
import os
import re
import ssl
import urllib.request

from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright

from core.browser import goto_with_retry
from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import ec_service, eservices_shared, guideline_http

GV_URL = f"{ec_service.TNREGINET_ORIGIN}/{guideline_http.HOME_PATH}"
# Sale deed: stamp duty on the higher of sale price and guideline value. The registration fee was cut from 4% to 2%
# in April 2023 (some websites still show 4%). These defaults must match frontend/src/tools/data/saleDeed.json
# (checked by tests/test_shared_rates.py); set STAMP_DUTY_PCT / REG_FEE_PCT in .env to change both the land report
# and the Tools calculator, which reads them from GET /api/guideline/rates.
DEFAULT_STAMP_DUTY_PCT, DEFAULT_REG_FEE_PCT = 7.0, 2.0
RATES_CHECKED = "November 2026"
STAMP_DUTY_PCT = float(os.environ.get("STAMP_DUTY_PCT", DEFAULT_STAMP_DUTY_PCT))
REG_FEE_PCT = float(os.environ.get("REG_FEE_PCT", DEFAULT_REG_FEE_PCT))
SOURCE = "Registration Department – tnreginet.gov.in (Guideline Value)"
MAX_STREET_TRIES = 2              # street-rate searches per lookup (each one can send several portal requests)
STREET_UA = "PlotIntel/1.0 (land record lookup)"
RATES_SOURCE = "TNREGINET (tnreginet.gov.in) stamp duty and registration fee details"


def rates() -> dict:
    """The sale-deed rates this fetcher uses, for the Tools calculator."""
    custom = (STAMP_DUTY_PCT, REG_FEE_PCT) != (DEFAULT_STAMP_DUTY_PCT, DEFAULT_REG_FEE_PCT)
    return {"stamp_duty_pct": STAMP_DUTY_PCT, "reg_fee_pct": REG_FEE_PCT,
            "checked": "set in the fetcher's settings" if custom else RATES_CHECKED,
            "source": "STAMP_DUTY_PCT / REG_FEE_PCT" if custom else RATES_SOURCE}
SUBMIT_RE = re.compile("Submit", re.I)
HEADING_RE = re.compile("Guideline Value", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).upper()


def _pick(select, wanted, what):
    """Select the option matching `wanted` using the shared ranking rules."""
    select.locator("option").nth(1).wait_for(state="attached", timeout=20000)
    opts = [(v, t) for v, t in eservices_shared._options(select) if v and not re.search(r"select", t, re.I)]
    _, hit = guideline_http.match(opts, wanted, what)
    select.select_option(label=hit)
    return hit


# Registration zone/district names (and map aliases) whose Guideline Search dropdown uses the revenue district.
_REG_TO_GV_DISTRICT = {
    "chennai central": "Chennai",
    "chennai north": "Chennai",
    "chennai south": "Chennai",
    "tambaram": "Chengalpattu",
    "madurai north": "Madurai",
    "madurai south": "Madurai",
    "coimbatore north": "Coimbatore",
    "coimbatore south": "Coimbatore",
    "salem east": "Salem",
    "salem west": "Salem",
    "gobichettipalayam": "Erode",
    "ooty": "Nilgiris",
    "the nilgiris": "Nilgiris",
    "chidambaram": "Cuddalore",
    "viruthachalam": "Cuddalore",
    "tindivanam": "Viluppuram",
    "palani": "Dindigul",
    "periyakulam": "Theni",
    "karaikudi": "Sivagangai",
    "kumbakonam": "Thanjavur",
    "pattukkottai": "Thanjavur",
    "cheranmahadevi": "Tirunelveli",
    "palayankottai": "Tirunelveli",
    "marthandam": "Kanniyakumari",
    "tuticorin": "Thoothukkudi",
    "trichy": "Thiruchirappalli",
    "tiruchirappalli": "Thiruchirappalli",
    "tirupathur": "Thirupathur",
    "cheyyar": "Tiruvannamalai",
}


def _gv_district_candidates(reg_district: str, hint_district: str = "") -> list[str]:
    """Ordered TNREGINET Guideline Search district names for an EC registration district."""
    inputs = [re.sub(r"\s+", " ", raw or "").strip() for raw in (reg_district, hint_district)]
    out = []
    for n in inputs:
        if not n:
            continue
        cand = _REG_TO_GV_DISTRICT.get(n.lower(), n)
        if cand not in out:
            out.append(cand)
    return out


# Urban neighborhoods and town surveys whose map name differs from TNREGINET's EC/Guideline village name.
_URBAN_PLACE_HINTS = {
    ("chennai", "anna nagar"): [
        ("Chennai", "Villivakkam", "VILLIVAKKAM"),
        ("Chennai", "AnnaNagar", "THIRUMANGALAM"),
        ("Chennai", "AnnaNagar", "MULLAM"),
        ("Chennai", "AnnaNagar", "NADUVAKKARAI"),
        ("Chennai", "AnnaNagar", "PERIAKUDAL"),
    ],
    ("chennai", "anna nagar west extension"): [
        ("Chennai", "Villivakkam", "PADI"),
        ("Chennai", "Villivakkam", "KORATTUR"),
        ("Chennai", "Konnur", "MUGAPPAIR"),
    ],
    ("chennai", "kk nagar"): [
        ("Chennai", "Virugambakkam", "Nesapakkam"),
        ("Chennai", "Ashok Nagar", "KODAMBAKKAM"),
        ("Chennai", "Virugambakkam", "Virugambakkam"),
    ],
    ("chennai", "choolaimedu"): [
        ("Chennai", "Kodambakkam", "PULIYUR"),
        ("Chennai", "Kodambakkam", "VADAAGARAM"),
    ],
    ("chennai", "shenoy nagar"): [
        ("Chennai", "AnnaNagar", "AMINJIKARAI"),
        ("Chennai", "AnnaNagar", "PERIAKUDAL"),
    ],
    ("chennai", "jawahar nagar"): [
        ("Chennai", "Sembiam", "PERAVALLUR"),
        ("Chennai", "Sembiam", "KOLATHUR"),
    ],
    ("chennai", "kilpauk"): [
        ("Chennai", "Periamet", "EGMORE"),
        ("Chennai", "AnnaNagar", "AYANAVARAM"),
        ("Chennai", "Periamet", "VEPERY"),
    ],
    ("chennai", "royapuram"): [
        ("Chennai", "Royapuram", "Tondaiarpet"),
        ("Chennai", "Chennai North Joint I", "MUTHIALPET"),
    ],
    ("chennai", "new washermanpet"): [("Chennai", "Royapuram", "Tondaiarpet")],
    ("chennai", "washermanpet"): [("Chennai", "Royapuram", "Tondaiarpet"), ("Chennai", "Purasaivakkam", "PERAMBUR")],
    ("chennai", "vyasarpadi"): [("Chennai", "Purasaivakkam", "PERAMBUR"), ("Chennai", "Madhavaram", "ERUKANCHERRY")],
    ("chennai", "abhiramapuram"): [
        ("Chennai", "Mylapore", "MYLAPORE"),
        ("Chennai", "Chennai Central Joint I", "Mylapore Part 1"),
        ("Chennai", "Chennai Central Joint I", "Mylapore Part 2"),
    ],
    ("chennai", "alwarpet"): [
        ("Chennai", "Mylapore", "MYLAPORE"),
        ("Chennai", "Chennai Central Joint I", "Mylapore Part 1"),
    ],
    ("chennai", "kotturpuram"): [
        ("Chennai", "Adayar", "KOTTUR"),
        ("Chennai", "Chennai South Joint I", "Government farm"),
    ],
    ("chennai", "guindy"): [
        ("Chennai", "Adayar", "VENKATAPURAM"),
        ("Chennai", "Chennai South Joint I", "Ekkaduthangal"),
        ("Chennai", "Alandur", "Alandur Guindy"),
    ],
    ("chennai", "iit madras"): [
        ("Chennai", "Adayar", "VENKATAPURAM"),
        ("Chennai", "Velacheri", "Velachery"),
    ],
    ("chennai", "nandanam"): [
        ("Chennai", "Adayar", "VENKATAPURAM"),
        ("Chennai", "Thiyagaraya nagar", "Mambalam"),
    ],
    ("chennai", "thousand lights"): [
        ("Chennai", "Chennai Central Joint II", "NUNGAMBAKKAM"),
        ("Chennai", "Triplicane", "TRIPLICANE"),
    ],
    ("chennai", "chennai port trust"): [("Chennai", "Sowcarpet", "MUTHIYALPET"), ("Chennai", "Chennai North Joint I", "MUTHIALPET")],
    ("chennai", "chennai harbour"): [("Chennai", "Chennai North Joint I", "MUTHIALPET"), ("Chennai", "Sowcarpet", "MUTHIYALPET")],
    ("chennai", "mogappair east"): [("Chennai", "Konnur", "MUGAPPAIR")],
    ("chennai", "ambattur industrial estate"): [("Chennai", "Konnur", "MANNURPET"), ("Chennai", "Konnur", "PATTRAVAKKAM"), ("Chennai", "Ambattur", "AMBATTUR")],
    ("chennai", "banu nagar"): [("Chennai", "Ambattur", "THIRUMULLAIVOYAL"), ("Chennai", "Ambattur", "AMBATTUR")],
    ("chennai", "kovilambakkam"): [("Chengalpattu", "Pallavaram", "KOVILAMBAKKAM")],
    ("chennai", "meenambakkam"): [("Chengalpattu", "Pammal", "MEENAMBAKKAM"), ("Chennai", "Alandur", "NANGANALLUR")],
    ("chengalpattu", "chromepet"): [
        ("Chengalpattu", "Pallavaram", "HASTINAPURAM"),
        ("Chengalpattu", "Pallavaram", "ZAMINPALLAVARAM"),
        ("Chengalpattu", "Pallavaram", "NEMILICHERRY"),
    ],
    ("chengalpattu", "tambaram"): [("Chengalpattu", "Tambaram Joint 1", "Tambaram")],
    ("chengalpattu", "anakaputhur"): [("Chengalpattu", "Pammal", "ANAKAPUTHUR")],
    ("chengalpattu", "chengalpattu"): [("Chengalpattu", "Chengleput Joint I", "Chengalpattu Town")],
    ("chengalpattu", "madurantakam"): [("Chengalpattu", "Madurandakam", "Madhuranthagam")],
    ("krishnagiri", "hosur"): [("Krishnagiri", "Hozur", "HOSUR")],
    ("krishnagiri", "krishnagiri"): [("Krishnagiri", "Krishnagiri Joint I", "KRISHNAGIRI")],
    ("thiruvallur", "avadi"): [("Thiruvallur", "Avadi", "PARUTHIPATTU"), ("Thiruvallur", "Avadi", "SEKKADU")],
    ("thiruvallur", "pattabiram"): [("Thiruvallur", "Avadi", "PARUTHIPATTU"), ("Thiruvallur", "Avadi", "SEKKADU")],
    ("thiruvallur", "ariyaloor village"): [("Thiruvallur", "Redhills", "ARIYALUR")],
    ("dharmapuri", "dharmapuri"): [("Dharmapuri", "Dharmapuri Joint I", "DHARMAPURI MUNICIPALITY")],
    ("ranipet", "arakkonam"): [("Ranipet", "Arakkonam", "Arakonam A Ward"), ("Ranipet", "Arakkonam", "Arakonam B Ward"), ("Ranipet", "Arakkonam", "Arakonam C Ward"), ("Ranipet", "Arakkonam", "Arakonam D Ward")],
    ("ranipet", "walajapet"): [("Ranipet", "Walaja", "Ranipet Ward D Block 1")],
    ("thiruvarur", "mannargudi"): [("Thiruvarur", "Mannarkudi", "WARD 1"), ("Thiruvarur", "Mannarkudi", "WARD 2")],
    ("mayiladuthurai", "sirkazhi"): [("Mayiladuthurai", "Seerkazhi", "Sirkali")],
    ("karur", "karur"): [("Karur", "Karur Joint I", "Karur Survey Ward II")],
    ("pudukkottai", "aranthangi"): [("Pudukkottai", "Aranthangi", "Aranthangi")],
    ("tenkasi", "shencottai"): [("Tenkasi", "Senkottai", "Shencottai Town A Block"), ("Tenkasi", "Senkottai", "Shencottai Town B Block")],
    ("tenkasi", "courtalam"): [("Tenkasi", "Tenkasi Joint II", "Courtalam")],
    ("madurai", "jaihindpuram"): [("Madurai", "Madurai South Joint I", "Town Survey Ward 2"), ("Madurai", "Madurai South Joint 4", "Melmadurai")],
    ("kanniyakumari", "nagercoil"): [("Kanniyakumari", "Kanyakumari Joint I", "NAGERCOIL"), ("Kanniyakumari", "Kanyakumari Joint I", "NAGERCOIL NORTH TOWN")],
    ("kanniyakumari", "rv puram"): [("Kanniyakumari", "Kanyakumari Joint I", "NAGERCOIL")],
    ("kanniyakumari", "krishnancoil"): [("Kanniyakumari", "Kanyakumari Joint I", "NAGERCOIL NORTH TOWN")],
    ("kanniyakumari", "vadasery"): [("Kanniyakumari", "Kanyakumari Joint I", "VADIVEESWARAM NORTH TOWN")],
    ("kanniyakumari", "kottar"): [("Kanniyakumari", "Kanyakumari Joint I", "VADIVEESWARAM SOUTH TOWN")],
}


def _name_variants(village: str) -> list[str]:
    """Clean search variants for EC lookup (strip '(rev. ...)', 'Town', parentheticals)."""
    if not village:
        return []
    out = []
    no_par = re.sub(r"\s*\([^)]*\)", "", village).strip()
    no_town = re.sub(r"\s+(?:Town|Rural|Village)$", "", no_par, flags=re.I).strip()
    candidates = [village.strip(), no_par, no_town]
    for p in re.findall(r"\(([^)]+)\)", village):
        if not p.lower().startswith("rev."):
            candidates.append(p.strip())
    for c in candidates:
        c = re.sub(r"\s+", " ", c).strip()
        if c and c not in out:
            out.append(c)
    return out


def _places(payload) -> list[tuple[str, str, str]]:
    """Ordered candidate (reg_district, sro, reg_village) tuples for this plot."""
    if payload.get("reg_district") and payload.get("sro") and payload.get("reg_village"):
        return [(payload["reg_district"], payload["sro"], payload["reg_village"])]

    hint_d = payload.get("district", "")
    hint_gv = (_gv_district_candidates(hint_d) or [""])[0].lower()
    raw_v = payload.get("village", "")
    variants = _name_variants(raw_v)

    places = []
    seen = set()

    def add_place(d, sro, v):
        key = (d.lower(), sro.lower(), v.lower())
        if key not in seen:
            seen.add(key)
            places.append((d, sro, v))

    # 1. Exact/cleaned EC index match (including re-districted zones mapped to the same GV revenue district)
    ec_matches = []
    for q in variants:
        try:
            r = ec_service.find_village(q, hint_d)
        except FetchError:
            r = {"matches": []}
        ms = [
            m for m in r.get("matches", [])
            if m.get("in_hint_district")
            or (hint_gv and (_gv_district_candidates(m.get("district", "")) or [""])[0].lower() == hint_gv)
        ]
        good = [m for m in ms if m["score"] >= 0.9]
        if good:
            ec_matches.extend(good)
            break

    # 2. Urban neighborhood/town overrides (prepend so exact multi-village urban hints run if EC had none)
    for key_d in {hint_d.lower(), hint_gv}:
        for q in variants:
            for item in _URBAN_PLACE_HINTS.get((key_d, q.lower()), []):
                add_place(*item)

    for m in ec_matches:
        add_place(m["district"], m["sro"], m["village"])

    # 3. Last resort: allow strong (>= 0.9) cross-border match, >= 0.8 in hint district, or taluk lookup
    if not places and raw_v:
        for q in [*variants, *([payload.get("taluk", "")] if payload.get("taluk") else [])]:
            if not q:
                continue
            try:
                r = ec_service.find_village(q, hint_d)
            except FetchError:
                continue
            for m in r.get("matches", []):
                if m["score"] >= 0.9 or (m.get("in_hint_district") and m["score"] >= 0.8):
                    add_place(m["district"], m["sro"], m["village"])
            if places:
                break

    if not places:
        raise FetchError("The Sub-Registrar office for this village is not known. Fetch the EC for this plot "
                         "first, which selects the office, then try again.", 400)
    return places[:6]


def _place(payload):
    return _places(payload)[0]


def _read_rows(table) -> list[dict]:
    rows = []
    for tr in table.locator("tbody tr").all():
        cells = [c.strip() for c in tr.locator("td").all_inner_texts()]
        if len(cells) >= 4:
            rows.append({"survey": cells[1], "value_british": cells[2], "value_metric": cells[3],
                         "classification": cells[4] if len(cells) > 4 else "",
                         "effective_from": cells[5] if len(cells) > 5 else ""})
    return rows


def _street_candidates(payload: dict) -> list[str]:
    """Candidate street names for an urban plot from explicit input or reverse-geocoding (lat, lng)."""
    out = []
    _house_re = re.compile(r"^(?:no\.?\s*|plot\s*(?:no\.?)?\s*)?\d+[a-z]?(?:[/\-]\d+[a-z]?)*[\s,]+", re.I)

    def add(raw: str):
        s = _house_re.sub("", re.sub(r"\s+", " ", raw or "")).strip().upper()
        if not s:
            return
        if s not in out:
            out.append(s)
        w = re.findall(r"[A-Z0-9]+", s)
        if len(w) >= 2 and len(w[0]) + len(w[1]) <= 14:
            merged = " ".join([w[0] + w[1], *w[2:]])
            if merged not in out:
                out.append(merged)

    add(payload.get("street", ""))
    lat, lng = payload.get("lat"), payload.get("lng")
    if lat is None or lng is None:
        return out
    ctx = ssl.create_default_context()
    ag, nom = {}, {}
    for url, target in [
        (f"https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/reverseGeocode?f=json&location={lng},{lat}", "ag"),
        (f"https://tngis.tn.gov.in/nominatim/reverse.php?lat={lat}&lon={lng}&format=jsonv2&zoom=17", "nom"),
    ]:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": STREET_UA}), context=ctx, timeout=6) as r:
                data = json.loads(r.read().decode("utf-8", errors="replace"))
            if target == "ag":
                ag = data.get("address") or {}
            else:
                nom = data.get("address") or {}
        except Exception:
            pass
    ag_addr = _house_re.sub("", ag.get("Address") or ag.get("StreetName") or "").strip()
    ag_sec = (ag.get("Sector") or "").strip()
    nom_rd = (nom.get("road") or "").strip()
    for raw in [
        ag_addr,
        f"{ag_sec} {nom_rd}" if ag_sec and nom_rd else "",
        f"{ag_sec} {ag_addr}" if ag_sec and ag_addr and ag_sec.lower() not in ag_addr.lower() else "",
        nom_rd,
        ag_sec,
    ]:
        add(raw)
    return out


def _answer(payload: dict, survey: str, got, head, rows, via: str, cached: bool = False, match_type: str = "survey") -> dict:
    """the reply for a search that found `rows` (possibly none) in place `got` (district, SRO, village)"""
    place = {"reg_district": got[0], "sro": got[1], "reg_village": got[2]}
    common = {"place": place, "via": via, "cached": cached}
    if not rows:
        return {"status": "none", "message": f"tnreginet.gov.in lists no guideline value for survey {survey} in {got[2]}.",
                **common}
    if match_type == "street":
        best = rows[:1]
        exact = best
    else:
        sv = _norm(survey)
        sub = _norm(str(payload.get("sub_division") or ""))
        wanted = (f"{sv}/{sub}", f"{sv}-{sub}")
        exact = [r for r in rows if sub and sub != "-" and _norm(r["survey"]) in wanted]
        pref = [
            r for r in rows
            if sub and sub != "-" and (_norm(r["survey"]).startswith(f"{sv}/{sub}") or _norm(r["survey"]).startswith(f"{sv}-{sub}"))
        ]
        same = [r for r in rows if _norm(r["survey"]).split("/")[0].split("-")[0] == sv]
        best = (exact or pref or same or rows)[:1]
    print(f"[guideline] {len(rows)} row(s) via {via}{' (cached)' if cached else ''}; "
          f"picked {best[0]['survey'] if best else '-'}", flush=True)
    out = {"status": "success", "rows": rows[:40], "best": best[0] if best else None,
           "exact_subdiv": bool(exact), "header": head, **common,
           "stamp_duty_pct": STAMP_DUTY_PCT, "reg_fee_pct": REG_FEE_PCT, "source": SOURCE}
    if match_type != "survey":
        out["match_type"] = match_type
    return out


class _StreetFallback:
    """Street-rate fallback for one lookup: geocodes the plot once and caps the portal searches."""

    def __init__(self, payload: dict):
        self.payload = payload
        self._streets = None
        self.tries_left = MAX_STREET_TRIES

    def streets(self) -> list[str]:
        if self._streets is None:
            self._streets = _street_candidates(self.payload)
        return self._streets


def _try_street(payload: dict, survey: str, fallback: "_StreetFallback", d_cand: str, p_sro: str,
                p_vil: str) -> dict | None:
    if fallback.tries_left <= 0:
        return None
    streets = fallback.streets()
    if not streets:
        return None
    fallback.tries_left -= 1
    try:
        st = guideline_http.search_street(ec_service.TNREGINET_ORIGIN, d_cand, p_sro, p_vil, streets)
        if st and st["rows"]:
            return _answer(payload, survey, st["place"], st["header"], st["rows"],
                           "http-street", st["cached"], match_type="street")
    except FetchError as e:
        print(f"[guideline] street fallback failed ({e})", flush=True)
    return None


def _split_alnum_survey(survey: str) -> tuple[str, str] | None:
    """Split '35A' into ('35', 'A') so guideline searches can fall back to the numeric base survey."""
    m = re.match(r"^(\d+)\s*[/-]?\s*([A-Za-z][A-Za-z0-9/\-]*)$", survey.strip())
    return (m.group(1), m.group(2)) if m else None


def _base_survey_fallback(payload: dict, survey: str, places: list, mode: str) -> dict | None:
    """Retry TNREGINET guideline search with the numeric base survey (e.g. '35' for '35A')."""
    split = _split_alnum_survey(survey)
    if not split:
        return None
    base, inferred_sub = split
    sub_payload = payload if payload.get("sub_division") else {**payload, "sub_division": inferred_sub}
    if mode != "browser":
        for r_dist, p_sro, p_vil in places:
            for d_cand in _gv_district_candidates(r_dist, payload.get("district", "")):
                try:
                    r = guideline_http.search(ec_service.TNREGINET_ORIGIN, d_cand, p_sro, p_vil, base)
                    if r["rows"]:
                        return _answer(sub_payload, base, r["place"], r["header"], r["rows"], "http", r["cached"])
                except FetchError as e:
                    if e.status_code != 400:
                        break
    r_dist, sro, reg_village = places[0]
    gv_district = _gv_district_candidates(r_dist, payload.get("district", ""))[0]
    ans = _lookup_browser(sub_payload, base, gv_district, sro, reg_village)
    return ans if ans.get("status") == "success" else None


def lookup(payload: dict) -> dict:
    """Plain HTTP first (about 2 s, cached); the browser only if that fails for a reason other than the input, or for
    a survey number that is not all digits (the HTTP search takes digits only). GUIDELINE_MODE=http or browser forces
    one way."""
    survey = str(payload.get("survey_no") or "").strip()
    if not survey:
        raise FetchError("survey_no is required", 400)
    places = _places(payload)
    fallback = _StreetFallback(payload)
    reg_district, sro, reg_village = places[0]
    gv_district = _gv_district_candidates(reg_district, payload.get("district", ""))[0]
    print(f"[guideline] {gv_district} (ec: {reg_district}) / {sro} / {reg_village} survey {survey!r}", flush=True)
    mode = os.environ.get("GUIDELINE_MODE", "auto").strip().lower()
    if mode != "browser" and (mode == "http" or guideline_http.SURVEY_RE.match(survey)):
        last_400 = None
        first_none = None
        for r_dist, p_sro, p_vil in places:
            for d_cand in _gv_district_candidates(r_dist, payload.get("district", "")):
                try:
                    r = guideline_http.search(ec_service.TNREGINET_ORIGIN, d_cand, p_sro, p_vil, survey)
                    if r["rows"]:
                        return _answer(payload, survey, r["place"], r["header"], r["rows"], "http", r["cached"])
                    if street_ans := _try_street(payload, survey, fallback, d_cand, p_sro, p_vil):
                        return street_ans
                    if first_none is None:
                        first_none = _answer(payload, survey, r["place"], r["header"], [], "http", r["cached"])
                except FetchError as e:
                    if e.status_code == 400:
                        if "village list has no" in str(e):
                            if street_ans := _try_street(payload, survey, fallback, d_cand, p_sro, p_vil):
                                return street_ans
                        last_400 = e
                        continue
                    if mode == "http":
                        raise
                    print(f"[guideline] plain HTTP failed ({e}); trying the browser", flush=True)
                    last_400 = None
                    break
            else:
                continue
            break
        if first_none is not None:
            return first_none
        if last_400 is not None:
            raise last_400
    ans = _lookup_browser(payload, survey, gv_district, sro, reg_village)
    if ans.get("status") == "none":
        if base_ans := _base_survey_fallback(payload, survey, places, mode):
            return base_ans
        for r_dist, p_sro, p_vil in places:
            for d_cand in _gv_district_candidates(r_dist, payload.get("district", "")):
                if street_ans := _try_street(payload, survey, fallback, d_cand, p_sro, p_vil):
                    return street_ans
    return ans


def _lookup_browser(payload: dict, survey: str, reg_district: str, sro: str, reg_village: str) -> dict:
    with sync_playwright() as pw:
        browser = eservices_shared.launch_browser(pw, PLAYWRIGHT_HEADLESS, hosts=("tnreginet.gov.in",))
        try:
            page = browser.new_context().new_page()
            goto_with_retry(page, GV_URL, timeout=60000, tag="guideline")
            try:
                page.locator("#MobileAppModal").get_by_text("×").click(timeout=4000)
            except PWTimeout:
                pass
            try:
                page.get_by_text("Survey Number", exact=True).first.click(timeout=15000)
            except PWTimeout:
                raise FetchError(f"The tnreginet.gov.in guideline value page did not show the 'Survey Number' search. "
                                 f"Debug: {eservices_shared.save_debug([page], 'guideline_no_form')}", 502)
            page.wait_for_timeout(500)
            got = (_pick(page.locator("#districtList"), reg_district, "district"),
                   _pick(page.locator("#SROList"), sro, "SRO"),
                   _pick(page.locator("#villageList"), reg_village, "village"))
            page.locator("#surveyName").fill(survey)
            page.locator("#docTypeForm").get_by_role("button", name=SUBMIT_RE).click()
            table = page.locator("table").filter(has_text=HEADING_RE).first
            try:
                table.wait_for(state="visible", timeout=20000)
            except PWTimeout:
                return _answer(payload, survey, got, [], [], "browser")
            head = [c.strip() for c in table.locator("thead th, tr:first-child th").all_inner_texts()]
            rows = _read_rows(table)
        finally:
            browser.close()
    return _answer(payload, survey, got, head, rows, "browser")
