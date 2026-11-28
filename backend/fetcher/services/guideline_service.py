"""Guideline value from tnreginet.gov.in (Registration Department); no captcha or login.

The "Survey Number" tab takes #districtList, #SROList, #villageList and #surveyName and answers with a
table headed "Guideline Value": [Sl, Survey/Sub-div, value (British units), value (metric),
classification, effective from]. District, SRO and village are the Registration Department's names,
from the EC step when it ran, else from the EC village index.
"""
import difflib
import os
import re

from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright

from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import ec_service, eservices_shared

GV_URL = f"{ec_service.TNREGINET_ORIGIN}/portal/webHP?requestType=ApplicationRH&actionVal=homePage&screenId=114&UserLocaleID=en"
# Sale deed: stamp duty on the higher of sale price and guideline value.
STAMP_DUTY_PCT = float(os.environ.get("STAMP_DUTY_PCT", "7"))
# Published sources differ on the registration fee (2% since Dec 2023, or 4%); confirm on tnreginet.
REG_FEE_PCT = float(os.environ.get("REG_FEE_PCT", "2"))
SOURCE = "Registration Department – tnreginet.gov.in (Guideline Value)"
SUBMIT_RE = re.compile("Submit", re.I)
HEADING_RE = re.compile("Guideline Value", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).upper()


def _pick(select, wanted, what):
    """Select the option whose text matches `wanted`, else contains it, else is the closest spelling."""
    select.locator("option").nth(1).wait_for(state="attached", timeout=20000)
    opts = [(v, t) for v, t in eservices_shared._options(select) if v and not re.search(r"select", t, re.I)]
    w = re.sub(r"\s+", " ", wanted or "").strip().lower()
    hit = next((t for _, t in opts if t.lower() == w), None) or next((t for _, t in opts if w and w in t.lower()), None)
    if not hit:
        keys = {eservices_shared._name_key(t): t for _, t in opts}
        close = difflib.get_close_matches(eservices_shared._name_key(wanted), list(keys), n=1, cutoff=0.8)
        hit = keys[close[0]] if close else None
    if not hit:
        raise FetchError(f"The tnreginet.gov.in guideline value {what} list has no '{wanted}'. It shows: "
                         f"{', '.join(t for _, t in opts[:12])}…", 400)
    select.select_option(label=hit)
    return hit


def _place(payload):
    """Registration district / SRO / village names for this plot."""
    if payload.get("reg_district") and payload.get("sro") and payload.get("reg_village"):
        return payload["reg_district"], payload["sro"], payload["reg_village"]
    try:
        r = ec_service.find_village(payload.get("village", ""), payload.get("district", ""))
    except FetchError:
        r = {"matches": []}
    ms = [m for m in r.get("matches", []) if m.get("in_hint_district")] or r.get("matches", [])
    if not ms or ms[0]["score"] < 0.9:
        raise FetchError("The Sub-Registrar office for this village is not known. Fetch the EC for this plot "
                         "first, which selects the office, then try again.", 400)
    m = ms[0]
    return m["district"], m["sro"], m["village"]


def _read_rows(table) -> list[dict]:
    rows = []
    for tr in table.locator("tbody tr").all():
        cells = [c.strip() for c in tr.locator("td").all_inner_texts()]
        if len(cells) >= 4:
            rows.append({"survey": cells[1], "value_british": cells[2], "value_metric": cells[3],
                         "classification": cells[4] if len(cells) > 4 else "",
                         "effective_from": cells[5] if len(cells) > 5 else ""})
    return rows


def lookup(payload: dict) -> dict:
    survey = str(payload.get("survey_no") or "").strip()
    if not survey:
        raise FetchError("survey_no is required", 400)
    reg_district, sro, reg_village = _place(payload)
    print(f"[guideline] {reg_district} / {sro} / {reg_village} survey {survey!r}", flush=True)
    with sync_playwright() as pw:
        browser = eservices_shared.launch_browser(pw, PLAYWRIGHT_HEADLESS)
        try:
            page = browser.new_context().new_page()
            page.goto(GV_URL, timeout=90000)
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
                return {"status": "none", "message": f"tnreginet.gov.in lists no guideline value for survey {survey} "
                                                     f"in {got[2]}.",
                        "place": dict(zip(("reg_district", "sro", "reg_village"), got))}
            head = [c.strip() for c in table.locator("thead th, tr:first-child th").all_inner_texts()]
            rows = _read_rows(table)
        finally:
            browser.close()
    sub = str(payload.get("sub_division") or "").strip().upper()
    wanted = (f"{survey.upper()}/{sub}", f"{survey.upper()}-{sub}")
    exact = [r for r in rows if sub and sub != "-" and _norm(r["survey"]) in wanted]
    same = [r for r in rows if _norm(r["survey"]).split("/")[0].split("-")[0] == survey.upper()]
    best = (exact or same or rows)[:1]
    print(f"[guideline] {len(rows)} row(s); picked {best[0]['survey'] if best else '-'}", flush=True)
    return {"status": "success" if rows else "none", "rows": rows[:40], "best": best[0] if best else None,
            "exact_subdiv": bool(exact), "header": head,
            "place": {"reg_district": got[0], "sro": got[1], "reg_village": got[2]},
            "stamp_duty_pct": STAMP_DUTY_PCT, "reg_fee_pct": REG_FEE_PCT,
            "source": SOURCE}