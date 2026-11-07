import base64
import html
import os
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services.html_table import parse_html_table
from services import eservices_shared

ESERVICES_URL = "https://eservices.tn.gov.in/eservicesnew/index.html"
VIEW_PATTA_LINK_TEXT = "View Patta / Chitta / FMB - ("

REQUIRED_FIELDS = ["district", "taluk", "village"]   # + patta_no OR survey_no (see search_by)
# eservices messages that mean "fine, carry on"
OTP_OK_RE = re.compile(r"verified|success|has been sent|otp sent|generated", re.I)
SURVEY_INPUT = "#surveyNo"     # same ids as fmb_service / sources/eservices.py
SUBDIV_SELECT = "#subdivNo"

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "view_patta")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Conservative, generic markers - not the exact unconfirmed wording of the
# real "no record" page, just common phrases likely to appear on it. Update
# these once a real no-record response has been seen live.
NO_RESULT_MARKERS = ["no record", "not found", "invalid patta", "please enter valid", "does not exist"]


def get_hierarchy() -> dict:
    return eservices_shared.get_hierarchy()


def get_villages(district: str, taluk: str) -> list[dict]:
    return eservices_shared.get_villages(VIEW_PATTA_LINK_TEXT, district, taluk)


def _select_when_ready(select_locator, label_text: str, timeout: int = 15000) -> None:
    escaped = re.escape(label_text.strip())
    option_locator = select_locator.locator("option").filter(has_text=re.compile(escaped, re.IGNORECASE))
    option_locator.first.wait_for(state="attached", timeout=timeout)
    exact_text = option_locator.first.inner_text().strip()
    select_locator.select_option(label=exact_text)


def _capture_result_asset(captured: dict, response) -> None:
    # Live testing showed the visible page after Submit is just a disclaimer
    # note + Back/Home links - no certificate fields anywhere in its text.
    # That means the actual record is very likely rendered as a PDF or image
    # asset (like FMB's FMBMapService.jsp response), not as page text/DOM -
    # so this mirrors fmb_service.py's network capture as a fallback source.
    try:
        ctype = response.headers.get("content-type", "").lower()
        if response.status != 200 or not (ctype.startswith("application/pdf") or ctype.startswith("image/")):
            return
        body = response.body()
        existing = captured.get("body")
        if existing is None or len(body) > len(existing):
            captured["body"] = body
            captured["content_type"] = ctype
            captured["url"] = response.url
    except Exception:
        pass


def _choose_survey_mode(page) -> None:
    """The View Patta form has radios (#viewOpt) for 'Patta number' vs 'Survey number'.
    .first is the patta option (confirmed live). The survey option is picked by its value
    ('s…'/'sur…') and falls back to the second radio. Watch it once with
    PLAYWRIGHT_HEADLESS=false to confirm."""
    radios = page.locator("input[name='viewOpt'], #viewOpt")
    n = radios.count()
    for i in range(n):
        value = (radios.nth(i).get_attribute("value") or "").strip().lower()
        if value.startswith("s") or "sur" in value:
            radios.nth(i).check()
            return
    if n >= 2:
        radios.nth(1).check()
        return
    raise FetchError("Could not find the 'Survey Number' option on the View Patta form.", 502)


def _on_dialog(state: dict, dialog) -> None:
    """Keep the portal's alert text (e.g. 'Invalid OTP', 'No record') instead of losing it."""
    try:
        state.setdefault("dialogs", []).append(dialog.message)
        print(f"[view-patta] portal dialog: {dialog.message!r}")
    finally:
        dialog.dismiss()


def start_search(state: dict, payload: dict) -> dict:
    search_by = (payload.get("search_by") or "patta").strip().lower()
    if search_by not in ("patta", "survey"):
        raise FetchError("search_by must be 'patta' or 'survey'", 400)
    key_field = "patta_no" if search_by == "patta" else "survey_no"
    if not all(payload.get(f) for f in REQUIRED_FIELDS) or not payload.get(key_field):
        raise FetchError(f"district, taluk, village and {key_field} are all required", 400)

    district = payload["district"]
    taluk = payload["taluk"]
    village = payload["village"]

    print(f"[view-patta] start_search: district={district!r} taluk={taluk!r} village={village!r} "
          f"search_by={search_by} {key_field}={payload[key_field]!r}")

    captured: dict = {}

    try:
        pw = sync_playwright().start()
        browser = eservices_shared.launch_browser(pw, PLAYWRIGHT_HEADLESS)
        # eservices.tn.gov.in's TLS certificate is currently outside its
        # valid date range (ERR_CERT_DATE_INVALID) - confirmed live.
        context = browser.new_context(ignore_https_errors=ESERVICES_IGNORE_TLS)
        eservices_shared.be_gentle(context)
        context.on("response", lambda response: _capture_result_asset(captured, response))
        page = context.new_page()
    except Exception as e:
        print(f"[view-patta] browser launch failed: {e}")
        raise FetchError(f"Could not launch browser: {e}", 500)

    state["playwright"] = pw
    state["browser"] = browser
    state["context"] = context
    state["page"] = page
    state["patta_no"] = payload.get("patta_no", "")
    state["match_key"] = payload[key_field]      # used to find the result table
    state["captured"] = captured

    page.on("dialog", lambda dialog: _on_dialog(state, dialog))

    try:
        print("[view-patta] opening eservices.tn.gov.in")
        page.goto(ESERVICES_URL, timeout=60000)
        form_page = eservices_shared.open_form(context, page, VIEW_PATTA_LINK_TEXT)   # same tab or new tab
        if form_page is not page:                       # new tab: it needs the alert handler too
            form_page.on("dialog", lambda dialog: _on_dialog(state, dialog))
        page = form_page
        state["page"] = page

        district_select = page.locator("#districtCode")
        taluk_select = page.locator("#talukCode")
        village_select = page.locator("#villageCode")

        try:
            print("[view-patta] selecting district/taluk/village")
            # lists are filled by AJAX after the form appears (confirmed live) – wait for them
            eservices_shared.fill_location(page, payload)   # real dropdowns, by code then name
        except PlaywrightTimeoutError:
            raise FetchError(
                f"Could not find a dropdown option matching one of "
                f"district='{district}', taluk='{taluk}', village='{village}'. "
                f"Check the exact spelling on eservices.tn.gov.in's dropdowns.",
                400,
            )

        if search_by == "survey":
            _choose_survey_mode(page)
        else:
            page.locator("#viewOpt").first.check()
        page.locator("#landtype").first.check()

        if search_by == "survey":
            try:
                page.locator(SURVEY_INPUT).wait_for(state="visible", timeout=10000)
            except PlaywrightTimeoutError:
                raise FetchError("The survey-number field did not appear on the View Patta form "
                                 "(run with PLAYWRIGHT_HEADLESS=false to check the selector).", 502)
            state.setdefault("dialogs", [])
            state["dialogs"].clear()                  # only messages from this form fill count
            eservices_shared.fill_survey_and_subdivision(
                page, payload["survey_no"], payload.get("sub_division", ""), state["dialogs"],
                survey_sel=SURVEY_INPUT, subdiv_sel=SUBDIV_SELECT)
        else:
            page.locator("#pattaNo").fill(payload["patta_no"])
        if not payload.get("mobile_no"):
            print("[view-patta] form filled - waiting for the mobile number")
            return {"status": "filled"}
        print("[view-patta] requesting OTP")
        state["otp_note"] = eservices_shared.send_otp(page, payload["mobile_no"], state.setdefault("dialogs", []))
    except FetchError:
        raise
    except Exception as e:
        print(f"[view-patta] failed while filling form: {e}")
        path = eservices_shared.save_debug([page], "patta_fill_failed")
        raise FetchError(f"Failed while filling form: {e} (debug: {path})", 500)

    print("[view-patta] OTP requested - waiting for the user to submit it")
    return {"status": "otp_sent", **(state.get("otp_note") or {})}


def send_otp(state: dict, mobile_no: str) -> dict:
    try:
        note = eservices_shared.send_otp(state["page"], mobile_no, state.setdefault("dialogs", []))
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Could not request the OTP: {e}", 500)
    return {"status": "otp_sent", **note}


# Confirmed live: the certificate's trailing disclaimer ("the above
# information is computer-generated, verify via barcode at eservices.tn.gov.in")
# sits in its own small <table> that also contains the patta reference number
# (it quotes it back), so a naive "smallest/first table containing patta_no"
# match grabs this footer instead of the real data table above it.
NOTE_TABLE_MARKERS = ["குறிப்பு", "barcode"]


def _find_result_table(page, patta_no: str, raw_text_len: int) -> str | None:
    """Best-effort structured extraction: the page's outer layout also uses
    <table> tags (common on older govt portals) wrapping the entire page, so
    this looks for the LARGEST table that contains the patta number, is not
    the disclaimer footer, and isn't suspiciously close to the full page's
    text length (a sign it's that outer wrapper, not the real result table)."""
    if not patta_no.strip():
        return None
    try:
        candidates = page.locator("table").filter(has_text=re.compile(re.escape(patta_no.strip())))
        count = candidates.count()
        if count == 0:
            return None
        best_html, best_len = None, -1
        for i in range(count):
            table = candidates.nth(i)
            text = table.inner_text()
            lowered = text.lower()
            if any(marker.lower() in lowered for marker in NOTE_TABLE_MARKERS):
                continue
            if raw_text_len and len(text) > raw_text_len * 0.85:
                continue
            html = table.inner_html()
            if len(html) > best_len:
                best_html, best_len = html, len(html)
        return best_html
    except Exception as e:
        print(f"[view-patta] could not inspect result tables: {e}")
        return None


def _generate_result_pdf(pw, table_html: str | None, raw_text: str, screenshot_path: str | None, pdf_path: str) -> None:
    sections = []
    if screenshot_path and os.path.exists(screenshot_path):
        with open(screenshot_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        sections.append(f'<h2>Result Page (screenshot)</h2><img src="data:image/png;base64,{b64}" />')
    if table_html:
        sections.append(f"<h2>Structured Summary</h2><table>{table_html}</table>")
    sections.append(f"<h2>Full Record Text</h2><pre>{html.escape(raw_text)}</pre>")   # portal text is not trusted HTML

    doc_html = f"""
    <html><head><meta charset="utf-8">
    <style>
      body {{ font-family: Arial, sans-serif; font-size: 11px; }}
      h1 {{ font-size: 16px; }}
      h2 {{ font-size: 13px; margin-top: 16px; }}
      pre {{ white-space: pre-wrap; word-break: break-word; }}
      img {{ max-width: 100%; }}
      table {{ border-collapse: collapse; width: 100%; font-size: 10px; }}
      th, td {{ border: 1px solid #333; padding: 4px; text-align: left; }}
    </style></head>
    <body>
      <h1>Patta / Chitta Record</h1>
      {''.join(sections)}
    </body></html>
    """
    pdf_browser = pw.chromium.launch(headless=True)
    try:
        pdf_page = pdf_browser.new_page()
        pdf_page.set_content(doc_html)
        pdf_page.pdf(
            path=pdf_path,
            format="A4",
            print_background=True,
            margin={"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"},
        )
    finally:
        pdf_browser.close()


def submit_otp(state: dict, sid: str, otp_text: str) -> dict:
    page = state["page"]
    captured = state.get("captured", {})

    dialogs = state.setdefault("dialogs", [])
    try:
        print("[view-patta] submitting OTP")
        page.get_by_role("textbox", name="OTP(6 digit)").fill(otp_text)
        seen = len(dialogs)
        page.get_by_role("button", name="Confirm OTP").click()

        # 1) wait for eservices' answer to Confirm OTP ("Your OTP has been verified..." or "Invalid OTP")
        reply = ""
        for _ in range(20):                                   # up to ~10 s
            page.wait_for_timeout(500)
            if len(dialogs) > seen:
                reply = dialogs[-1]
                break
        if reply:
            print(f"[view-patta] OTP reply: {reply!r}")
        if reply and not OTP_OK_RE.search(reply):
            return {"status": "failed", "message": f"eservices says: {reply}"}

        # 2) press Submit (eservices: "please click Submit button after clicking OK") and wait for the result
        seen = len(dialogs)
        before = len(page.locator("body").inner_text())
        submit = page.get_by_role("button", name=re.compile(r"^\s*Submit\s*$", re.I)).first
        if not submit.count():
            submit = page.locator("input[type=submit][value*='Submit' i], input[type=button][value*='Submit' i]").first
        submit.wait_for(state="visible", timeout=10000)
        submit.click()
        print("[view-patta] Submit clicked - waiting for the result")
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except PlaywrightTimeoutError:
            pass
        raw_text = page.locator("body").inner_text()
        for _ in range(16):                                   # result may render a little later
            if len(raw_text) > before + 100 or len(dialogs) > seen:
                break
            page.wait_for_timeout(500)
            raw_text = page.locator("body").inner_text()
        print(f"[view-patta] result page text length: {len(raw_text)} chars")

        after = [m for m in dialogs[seen:] if m and m.strip() and not OTP_OK_RE.search(m)]
        if after:
            print(f"[view-patta] portal raised a dialog after Submit: {after[-1]!r}")
            return {"status": "failed", "message": f"eservices says: {after[-1]}"}

        lowered = raw_text.lower()
        if len(raw_text.strip()) < 20 or any(marker in lowered for marker in NO_RESULT_MARKERS):
            print("[view-patta] result looks empty/failed - reporting failure instead of a raw dump")
            return {
                "status": "failed",
                "message": "No patta/chitta record was found for this search. The OTP may be incorrect, or no record exists for this combination.",
            }

        table_html = _find_result_table(page, state.get("match_key") or state.get("patta_no", ""), len(raw_text))
        print(f"[view-patta] structured result table found: {bool(table_html)}")

        if captured.get("body"):
            print(f"[view-patta] captured a {captured.get('content_type')} network response from {captured.get('url')} ({len(captured['body'])} bytes) - the real certificate may be here, not in the page text")
        else:
            print("[view-patta] no PDF/image network response captured")

        screenshot_path = os.path.join(DOWNLOAD_DIR, f"{sid}.png")
        try:
            page.screenshot(path=screenshot_path, full_page=True)
            print(f"[view-patta] saved full-page screenshot to {screenshot_path}")
        except Exception as e:
            screenshot_path = None
            print(f"[view-patta] could not capture screenshot: {e}")

        pdf_available = False
        pdf_path = os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")
        try:
            if captured.get("body") and captured.get("content_type", "").startswith("application/pdf"):
                with open(pdf_path, "wb") as f:
                    f.write(captured["body"])
            else:
                _generate_result_pdf(state["playwright"], table_html, raw_text, screenshot_path, pdf_path)
            pdf_available = True
            print(f"[view-patta] result PDF saved to {pdf_path}")
        except Exception as e:
            print(f"[view-patta] could not generate result PDF: {e}")

        parsed_fields, parsed_rows = parse_html_table(table_html) if table_html else ({}, [])

        return {
            "status": "success",
            "raw_text": raw_text,
            "table_html": table_html,
            "fields": parsed_fields,
            "rows": parsed_rows,
            "pdf_available": pdf_available,
        }
    except Exception as e:
        print(f"[view-patta] failed while submitting OTP: {e}")
        raise FetchError(f"Failed while submitting OTP: {e}", 500)


def download_path(sid: str) -> str:
    return os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")