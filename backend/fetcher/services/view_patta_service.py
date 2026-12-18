import base64
import html
import os
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError
from services.html_table import parse_html_table
from services import eservices_shared

ESERVICES_URL = eservices_shared.ESERVICES_URL
VIEW_PATTA_LINK_TEXT = "View Patta / Chitta / FMB - ("

REQUIRED_FIELDS = ["district", "taluk", "village"]
OTP_OK_RE = re.compile(r"verified|success|has been sent|otp sent|generated", re.I)
SURVEY_INPUT = "#surveyno, #surveyNo"
SUBDIV_SELECT = "#subdvnno, #subdivNo"
PATTA_INPUT = "#pattano, #pattaNo"

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "view_patta")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Generic phrases: the portal's exact "no record" wording has not been captured yet.
NO_RESULT_MARKERS = ["no record", "not found", "invalid patta", "please enter valid", "does not exist"]
# The certificate's disclaimer footer is its own small table that also quotes the patta number.
NOTE_TABLE_MARKERS = ["குறிப்பு", "barcode"]

send_otp = eservices_shared.request_otp


def get_hierarchy() -> dict:
    return eservices_shared.get_hierarchy()


def get_villages(district: str, taluk: str) -> list[dict]:
    return eservices_shared.get_villages(VIEW_PATTA_LINK_TEXT, district, taluk)


def _capture_result_asset(captured: dict, response) -> None:
    """Keep the largest PDF or image response: the record may arrive as an asset rather than page text."""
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
    """Tick the 'Survey number' radio (#viewOptSur / #viewOpt)."""
    loc = page.locator("#viewOptSur")
    if loc.count():
        loc.first.check()
        return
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
    raise FetchError("The 'Survey Number' option is missing from the eservices.tn.gov.in View Patta form.", 502)


def _choose_patta_mode(page) -> None:
    """Tick the 'Patta number' radio (#viewOptPt / #viewOpt)."""
    loc = page.locator("#viewOptPt")
    if loc.count():
        loc.first.check()
        return
    page.locator("#viewOpt").first.check()


def _choose_land_type(page, natham: bool = False) -> None:
    """Tick Rural (#landtypeR) or Natham (#landtypeN), falling back to #landtype."""
    target = page.locator("#landtypeN" if natham else "#landtypeR")
    if target.count():
        target.first.check()
        return
    page.locator("#landtype").first.check()


def fill_place(page, payload: dict) -> None:
    """District, taluk and village on an eservices form, with a clear error when one is not listed."""
    try:
        eservices_shared.fill_location(page, payload)
    except PlaywrightTimeoutError:
        raise FetchError(f"eservices.tn.gov.in has no dropdown option matching district '{payload.get('district')}', "
                         f"taluk '{payload.get('taluk')}' or village '{payload.get('village')}'. "
                         f"Check the spelling on the portal.", 400)
    except FetchError as e:
        msg = str(e)
        if "chennai" in (payload.get("district") or "").lower() and msg.lower().startswith("taluk "):
            raise FetchError(f"{msg} Core Chennai taluks are urban town-survey areas — use TSLR Extract (or Patta + FMB in TNGIS GI Viewer) instead of the Rural / Natham form.", 400)
        raise


def start_search(state: dict, payload: dict) -> dict:
    search_by = (payload.get("search_by") or "patta").strip().lower()
    if search_by not in ("patta", "survey"):
        raise FetchError("search_by must be 'patta' or 'survey'", 400)
    key_field = "patta_no" if search_by == "patta" else "survey_no"
    if not all(payload.get(f) for f in REQUIRED_FIELDS) or not payload.get(key_field):
        raise FetchError(f"district, taluk, village and {key_field} are all required", 400)

    print(f"[view-patta] start_search: district={payload['district']!r} taluk={payload['taluk']!r} "
          f"village={payload['village']!r} search_by={search_by} {key_field}={payload[key_field]!r}")
    captured: dict = {}
    state.update(patta_no=payload.get("patta_no", ""), match_key=payload[key_field], captured=captured)

    try:
        page = eservices_shared.open_eservices_form(state, VIEW_PATTA_LINK_TEXT, "view-patta",
                                                    lambda r: _capture_result_asset(captured, r))
        fill_place(page, payload)

        if search_by == "survey":
            _choose_survey_mode(page)
        else:
            _choose_patta_mode(page)
        _choose_land_type(page, bool(payload.get("natham")))

        if search_by == "survey":
            try:
                page.locator(SURVEY_INPUT).first.wait_for(state="visible", timeout=10000)
            except PlaywrightTimeoutError:
                raise FetchError("The survey number field did not appear on the eservices.tn.gov.in "
                                 "View Patta form.", 502)
            state["dialogs"].clear()                  # only messages from this form fill count
            eservices_shared.fill_survey_and_subdivision(
                page, payload["survey_no"], payload.get("sub_division", ""), state["dialogs"],
                survey_sel=SURVEY_INPUT, subdiv_sel=SUBDIV_SELECT)
        else:
            patta_box = page.locator(PATTA_INPUT).first
            patta_box.wait_for(state="visible", timeout=10000)
            patta_box.fill(payload["patta_no"])
        if not payload.get("mobile_no"):
            print("[view-patta] form filled - waiting for the mobile number")
            return {"status": "filled"}
        print("[view-patta] requesting OTP")
        state["otp_note"] = eservices_shared.send_otp(page, payload["mobile_no"], state["dialogs"])
    except FetchError:
        raise
    except Exception as e:
        print(f"[view-patta] failed while filling form: {e}")
        path = eservices_shared.save_debug([state["page"]] if state.get("page") else [], "patta_fill_failed")
        raise FetchError(f"eservices.tn.gov.in: could not fill the View Patta form: {e} (debug: {path})", 500)

    print("[view-patta] OTP requested - waiting for the user to submit it")
    return {"status": "otp_sent", **(state.get("otp_note") or {})}


def _find_result_table(page, patta_no: str, raw_text_len: int) -> str | None:
    """The largest table holding the patta number that is neither the disclaimer footer nor the page wrapper."""
    if not patta_no.strip():
        return None
    try:
        candidates = page.locator("table").filter(has_text=re.compile(re.escape(patta_no.strip())))
        best_html, best_len = None, -1
        for i in range(candidates.count()):
            table = candidates.nth(i)
            text = table.inner_text()
            lowered = text.lower()
            if any(marker.lower() in lowered for marker in NOTE_TABLE_MARKERS):
                continue
            if raw_text_len and len(text) > raw_text_len * 0.85:
                continue
            table_html = table.inner_html()
            if len(table_html) > best_len:
                best_html, best_len = table_html, len(table_html)
        return best_html
    except Exception as e:
        print(f"[view-patta] could not inspect result tables: {e}")
        return None


def _generate_result_pdf(pw, table_html: str | None, raw_text: str, screenshot_path: str | None, pdf_path: str,
                         pdf_title: str = "Patta / Chitta Record") -> None:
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
      <h1>{html.escape(pdf_title)}</h1>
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


def _wait_for_result(page, dialogs: list) -> tuple[object, str, int]:
    """Press Submit and return (result_page, page text, dialog count before Submit) once the result renders."""
    seen = len(dialogs)
    context = page.context
    before_pages = len(context.pages)
    before = len(page.locator("body").inner_text())
    submit = page.locator("#fin_sub_btn").first
    if not submit.count():
        submit = page.get_by_role("button", name=re.compile(r"^\s*Submit\s*$", re.I)).first
    if not submit.count():
        submit = page.locator("input[type=submit][value*='Submit' i], input[type=button][value*='Submit' i]").first
    submit.wait_for(state="visible", timeout=10000)
    submit.click()
    print("[view-patta] Submit clicked - waiting for the result")

    result_page = page
    for _ in range(40):
        page.wait_for_timeout(500)
        if len(dialogs) > seen:
            break
        swal = eservices_shared.read_and_dismiss_swal(page)
        if swal:
            dialogs.append(swal)
            break
        if len(context.pages) > before_pages:
            cand = context.pages[-1]
            try:
                cand.wait_for_load_state("domcontentloaded", timeout=5000)
                txt = (cand.locator("body").inner_text() or "").strip()
                if len(txt) > 30:
                    result_page = cand
                    raw_text = txt
                    print(f"[view-patta] result opened in popup tab: {len(raw_text)} chars")
                    return result_page, raw_text, seen
            except Exception:
                pass
        try:
            txt = page.locator("body").inner_text()
            if len(txt) > before + 100:
                print(f"[view-patta] result page text length: {len(txt)} chars")
                return result_page, txt, seen
        except Exception:
            pass

    raw_text = result_page.locator("body").inner_text()
    print(f"[view-patta] result page text length: {len(raw_text)} chars")
    return result_page, raw_text, seen


def _read_captcha_b64(page) -> str:
    """Wait briefly for ViewChitta's post-OTP arithmetic captcha image (#captcha_name) and return base64."""
    cap_part = page.locator("#captcha_part")
    if not cap_part.count():
        return ""
    for _ in range(16):
        if cap_part.is_visible():
            src = (page.locator("#captcha_name").get_attribute("src") or "").strip()
            if src.startswith("data:image") and "," in src:
                return src.split(",", 1)[1]
        page.wait_for_timeout(500)
    if cap_part.is_visible():
        img = page.locator("#captcha_name")
        if img.count() and img.is_visible():
            return base64.b64encode(img.screenshot()).decode("ascii")
    return ""


def _save_result(state: dict, sid: str, page, table_html: str | None, raw_text: str,
                 pdf_title: str = "Patta / Chitta Record") -> bool:
    """Save the record as a PDF (the captured one, else one built from the page); True when saved."""
    captured = state.get("captured", {})
    screenshot_path = os.path.join(DOWNLOAD_DIR, f"{sid}.png")
    try:
        page.screenshot(path=screenshot_path, full_page=True)
    except Exception as e:
        screenshot_path = None
        print(f"[view-patta] could not capture screenshot: {e}")
    pdf_path = download_path(sid)
    try:
        if captured.get("body") and captured.get("content_type", "").startswith("application/pdf"):
            with open(pdf_path, "wb") as f:
                f.write(captured["body"])
        else:
            _generate_result_pdf(state["playwright"], table_html, raw_text, screenshot_path, pdf_path,
                                 pdf_title=pdf_title)
        print(f"[view-patta] result PDF saved to {pdf_path}")
        return True
    except Exception as e:
        print(f"[view-patta] could not generate result PDF: {e}")
        return False


def _retry_captcha_if_open(page, msg: str) -> dict | None:
    """If the captcha block is still open after a validation error, refresh captcha so user keeps OTP."""
    try:
        cap = page.locator("#captcha_part")
        if cap.count() and cap.is_visible() and re.search(r"captcha|authentication", msg, re.I):
            ref = page.locator("#captcha_refresh").first
            if ref.count() and ref.is_visible():
                try:
                    ref.click(timeout=3000)
                    page.wait_for_timeout(600)
                except Exception:
                    pass
            b64 = _read_captcha_b64(page)
            if b64:
                return {
                    "status": "captcha",
                    "captcha_image_base64": b64,
                    "message": f"eservices.tn.gov.in says: {msg}. Enter the numeric answer and click Submit.",
                }
    except Exception:
        pass
    return None


def _finish_result(state: dict, sid: str, result_page, raw_text: str, dialogs: list, seen: int,
                   record_label: str = "Patta / Chitta", pdf_title: str = "Patta / Chitta Record") -> dict:
    after = [m for m in dialogs[seen:] if m and m.strip() and not OTP_OK_RE.search(m)]
    if after:
        msg = after[-1]
        print(f"[view-patta] portal raised a dialog after Submit: {msg!r}")
        retry = _retry_captcha_if_open(state["page"], msg)
        if retry:
            return retry
        return {"status": "failed", "message": f"eservices.tn.gov.in says: {msg}"}

    lowered = raw_text.lower()
    if len(raw_text.strip()) < 20 or any(marker in lowered for marker in NO_RESULT_MARKERS):
        return {
            "status": "failed",
            "message": (f"eservices.tn.gov.in returned no {record_label} record for this search. "
                        "The OTP/captcha may be wrong, or no record exists for these details."),
        }

    table_html = _find_result_table(result_page, state.get("match_key") or state.get("patta_no", ""), len(raw_text))
    print(f"[view-patta] structured result table found: {bool(table_html)}")
    pdf_available = _save_result(state, sid, result_page, table_html, raw_text, pdf_title=pdf_title)
    parsed_fields, parsed_rows = parse_html_table(table_html) if table_html else ({}, [])
    return {
        "status": "success",
        "raw_text": raw_text,
        "table_html": table_html,
        "fields": parsed_fields,
        "rows": parsed_rows,
        "pdf_available": pdf_available,
    }


def submit_otp(state: dict, sid: str, otp_text: str,
               record_label: str = "Patta / Chitta", pdf_title: str = "Patta / Chitta Record") -> dict:
    page = state["page"]
    dialogs = state.setdefault("dialogs", [])
    try:
        print("[view-patta] submitting OTP")
        reply = eservices_shared.confirm_otp(page, otp_text, dialogs)
        if reply:
            print(f"[view-patta] OTP reply: {reply!r}")
        if reply and not OTP_OK_RE.search(reply):
            return {"status": "failed", "message": f"eservices.tn.gov.in says: {reply}"}

        captcha_b64 = _read_captcha_b64(page)
        if captcha_b64:
            print("[view-patta] OTP verified - waiting for arithmetic captcha")
            return {
                "status": "captcha",
                "captcha_image_base64": captcha_b64,
                "message": "OTP verified. Enter the captcha value shown above and click Submit.",
            }

        # Legacy portal (no post-OTP captcha): press Submit straight away.
        result_page, raw_text, seen = _wait_for_result(page, dialogs)
        return _finish_result(state, sid, result_page, raw_text, dialogs, seen,
                              record_label=record_label, pdf_title=pdf_title)
    except FetchError:
        raise
    except Exception as e:
        print(f"[view-patta] failed while submitting OTP: {e}")
        raise FetchError(f"eservices.tn.gov.in: could not submit the OTP: {e}", 500)


def submit_captcha(state: dict, sid: str, captcha_text: str,
                   record_label: str = "Patta / Chitta", pdf_title: str = "Patta / Chitta Record") -> dict:
    page = state["page"]
    dialogs = state.setdefault("dialogs", [])
    try:
        if not (captcha_text or "").strip():
            raise FetchError("Enter the captcha value.", 400)
        page.locator("#captEntr").fill(captcha_text.strip())
        result_page, raw_text, seen = _wait_for_result(page, dialogs)
        return _finish_result(state, sid, result_page, raw_text, dialogs, seen,
                              record_label=record_label, pdf_title=pdf_title)
    except FetchError:
        raise
    except Exception as e:
        print(f"[view-patta] failed while submitting captcha: {e}")
        raise FetchError(f"eservices.tn.gov.in: could not submit the captcha: {e}", 500)


def download_path(sid: str) -> str:
    return os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")
