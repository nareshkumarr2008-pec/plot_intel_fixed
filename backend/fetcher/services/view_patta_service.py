import base64
import hashlib
import html
import os
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.config import PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services.html_table import parse_html_table
from services import eservices_shared, uploads

ESERVICES_URL = eservices_shared.ESERVICES_URL
VIEW_PATTA_LINK_TEXT = "View Patta / Chitta / FMB - ("

REQUIRED_FIELDS = ["district", "taluk", "village"]
OTP_OK_RE = re.compile(r"verified|success|has been sent|otp sent|generated", re.I)
SURVEY_INPUT = "#surveyno, #surveyNo"
SUBDIV_SELECT = "#subdvnno, #subdivNo"
PATTA_INPUT = "#pattano, #pattaNo"
OTP_INPUT = "#otp, input[name='otpno'], input[placeholder*='OTP' i]"
MOBILE_INPUT = "#mobileno, input[placeholder*='Mobile' i], input[name*='mobile' i]"

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "view_patta")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Generic phrases: the portal's exact "no record" wording has not been captured yet.
NO_RESULT_MARKERS = ["no record", "not found", "invalid patta", "please enter valid", "does not exist"]
# The certificate's disclaimer footer is its own small table that also quotes the patta number.
NOTE_TABLE_MARKERS = ["குறிப்பு", "barcode"]

_HUMAN_VERIFY_JS = """() => {
    const isVis = (el) => !!(el && (el.offsetParent !== null || el.getClientRects().length));
    let present = false;
    let verified = false;

    const tokenInputs = [...document.querySelectorAll(
        "input[name='cap-token'], input[name='cf-turnstile-response'], input[name='h-captcha-response'], input[name='g-recaptcha-response']"
    )];
    for (const inp of tokenInputs) {
        present = true;
        if ((inp.value || '').trim().length > 0) verified = true;
    }

    const capWidgets = [...document.querySelectorAll("cap-widget, [data-cap], [class*='cap-widget' i]")];
    for (const w of capWidgets) {
        if (!isVis(w)) continue;
        present = true;
        const txt = ((w.textContent || '') + ' ' + (w.shadowRoot ? (w.shadowRoot.textContent || '') : '')).trim();
        const chk = w.querySelector("input[type='checkbox']") || w.shadowRoot?.querySelector("input[type='checkbox']");
        if (
            w.hasAttribute('data-cap-solved') ||
            w.getAttribute('data-verified') === 'true' ||
            w.classList.contains('verified') ||
            w.classList.contains('solved') ||
            w.classList.contains('done') ||
            (chk && chk.checked) ||
            /you.?re a human|verified/i.test(txt)
        ) {
            verified = true;
        }
    }

    if (!present) {
        const frames = [...document.querySelectorAll("iframe[title*='human' i], iframe[src*='turnstile' i], iframe[src*='hcaptcha' i], iframe[src*='recaptcha' i]")];
        if (frames.some(isVis)) present = true;
    }

    if (!present) {
        const nodes = [...document.querySelectorAll("label, span, div, button")];
        for (const el of nodes) {
            if (!isVis(el) || el.children.length > 4) continue;
            const t = (el.innerText || '').trim();
            if (/^i['’]?m\\s+a\\s+human(\\b|\\s|$)/i.test(t)) {
                present = true;
                const box = el.closest("div, form, section") || el.parentElement;
                const chk = box?.querySelector("input[type='checkbox']");
                if ((chk && chk.checked) || /verified/i.test(box?.innerText || '')) verified = true;
                break;
            }
        }
    }
    return { present, verified };
}"""

_SCROLL_HUMAN_VERIFY_JS = """() => {
    const el = document.querySelector("cap-widget, [data-cap], [class*='cap-widget' i], iframe[title*='human' i], iframe[src*='turnstile' i], iframe[src*='hcaptcha' i], iframe[src*='recaptcha' i]")
        || [...document.querySelectorAll("label, span, div")].find(n => /^i['’]?m\\s+a\\s+human/i.test((n.innerText || '').trim()));
    if (el) el.scrollIntoView({ behavior: 'instant', block: 'center' });
}"""


def _patta_headless() -> bool:
    raw = os.environ.get("PATTA_HEADLESS")
    if raw is not None:
        return raw.strip().lower() not in ("false", "0", "no", "")
    if eservices_shared.can_show_browser():
        return False
    return PLAYWRIGHT_HEADLESS


def _inspect_human_verify(page) -> dict:
    try:
        res = page.evaluate(_HUMAN_VERIFY_JS)
        return {"present": bool(res.get("present")), "verified": bool(res.get("verified"))}
    except Exception:
        return {"present": False, "verified": False}


def _pop_out_for_human_verify(page, state: dict, payload: dict | None = None) -> dict:
    """Scroll the human-verification widget into view and restore the browser window for the user."""
    if payload is not None:
        state["mobile_no"] = (payload.get("mobile_no") or "").strip()
    state["human_verify"] = True
    state["post_verify_acted"] = False
    state["baseline_pages"] = len(page.context.pages)
    try:
        state["baseline_text_len"] = len((page.locator("body").inner_text() or "").strip())
    except Exception:
        state["baseline_text_len"] = 0
    state["seen_dialogs"] = len(state.get("dialogs", []))
    try:
        state["had_otp_box"] = bool(page.locator(OTP_INPUT).first.is_visible())
    except Exception:
        state["had_otp_box"] = False
    try:
        page.evaluate(_SCROLL_HUMAN_VERIFY_JS)
    except Exception:
        pass
    eservices_shared.set_window_state(page, "normal")
    print("[view-patta] popped out browser window for human verification", flush=True)
    return {
        "status": "human_verify",
        "message": "Patta details are filled in the browser window. Complete 'I'm a human' (and submit/OTP if prompted) there.",
    }


def send_otp(state: dict, mobile_no: str) -> dict:
    page = state.get("page")
    state["mobile_no"] = (mobile_no or "").strip()
    hv = _inspect_human_verify(page) if page is not None else {"present": False, "verified": False}
    if hv["present"] and not hv["verified"]:
        if _patta_headless():
            raise FetchError(
                "eservices.tn.gov.in requires 'I'm a human' verification, which cannot be shown in headless mode.",
                502,
            )
        return _pop_out_for_human_verify(page, state)
    return eservices_shared.request_otp(state, mobile_no)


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
    state.update(
        patta_no=payload.get("patta_no", ""),
        match_key=payload[key_field],
        captured=captured,
        district=payload.get("district", ""),
        taluk=payload.get("taluk", ""),
        village=payload.get("village", ""),
        survey_no=payload.get("survey_no", ""),
        sub_division=payload.get("sub_division", ""),
        search_by=search_by,
    )

    try:
        use_headless = _patta_headless()
        page = eservices_shared.open_eservices_form(
            state,
            VIEW_PATTA_LINK_TEXT,
            "view-patta",
            lambda r: _capture_result_asset(captured, r),
            headless=use_headless,
            start_minimized=not use_headless,
        )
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

        mobile_no = (payload.get("mobile_no") or "").strip()
        if mobile_no:
            mob_box = page.locator(MOBILE_INPUT).first
            try:
                if mob_box.count() and mob_box.is_visible():
                    mob_box.fill(mobile_no)
            except Exception:
                pass

        hv = _inspect_human_verify(page)
        if hv["present"] and not hv["verified"]:
            if use_headless:
                raise FetchError(
                    "eservices.tn.gov.in requires 'I'm a human' verification, which cannot be completed in headless mode. "
                    "Run on a desktop session or upload the downloaded Patta PDF.",
                    502,
                )
            return _pop_out_for_human_verify(page, state, payload)

        if not mobile_no:
            print("[view-patta] form filled - waiting for the mobile number")
            return {"status": "filled"}
        print("[view-patta] requesting OTP")
        state["otp_note"] = eservices_shared.send_otp(page, mobile_no, state["dialogs"])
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


def _submit_button(page):
    submit = page.locator("#fin_sub_btn").first
    if not submit.count():
        submit = page.get_by_role("button", name=re.compile(r"^\s*Submit\s*$", re.I)).first
    if not submit.count():
        submit = page.locator("input[type=submit][value*='Submit' i], input[type=button][value*='Submit' i]").first
    return submit


def _wait_for_result(page, dialogs: list) -> tuple[object, str, int]:
    """Press Submit and return (result_page, page text, dialog count before Submit) once the result renders."""
    seen = len(dialogs)
    context = page.context
    before_pages = len(context.pages)
    before = len(page.locator("body").inner_text())
    submit = _submit_button(page)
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


def _norm_place_text(value: str | None) -> str:
    s = re.sub(r"\([^)]*\)", "", str(value or "").lower())
    s = re.sub(r"\b(district|taluk|revenue|village|town)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s).replace("th", "t")


def _verify_eservices_match(state: dict, raw_text: str, fields: dict, rows: list) -> list[str]:
    """Verify retrieved Patta/A-Register text against requested survey number, sub-division and English place."""
    reasons: list[str] = []
    text = raw_text or ""
    want_survey = str(state.get("survey_no") or "").strip().upper()
    if want_survey:
        want_base = want_survey.split("/")[0].strip()
        if want_base and not re.search(rf"(?<![0-9A-Za-z]){re.escape(want_base)}(?![0-9A-Za-z])", text, re.I):
            reasons.append(f"requested survey {want_base!r} was not found in the returned extract")
        want_sub = str(state.get("sub_division") or "").strip().upper()
        if want_sub and want_sub != "-":
            sub_re = re.escape(want_sub)
            pair_re = rf"{re.escape(want_base)}\s*[/\-]\s*{sub_re}(?![0-9A-Za-z])"
            tok_re = rf"(?<![0-9A-Za-z]){sub_re}(?![0-9A-Za-z])"
            if not (re.search(pair_re, text, re.I) or re.search(tok_re, text, re.I)):
                reasons.append(f"requested sub-division {want_sub!r} was not found for survey {want_base!r}")

    for field_key, pat in (
        ("district", r"district|மாவட்டம்"),
        ("taluk", r"taluk|வட்டம்"),
        ("village", r"village|கிராமம்"),
    ):
        want_val = str(state.get(field_key) or "").strip()
        if not want_val or not re.search(r"[A-Za-z]", want_val):
            continue
        got_vals = [str(v) for k, v in (fields or {}).items() if re.search(pat, str(k), re.I)]
        latin_got = [g for g in got_vals if re.search(r"[A-Za-z]{3,}", g)]
        if latin_got:
            wn = _norm_place_text(want_val)
            if wn and not any(wn in _norm_place_text(g) or _norm_place_text(g) in wn for g in latin_got):
                reasons.append(f"{field_key} {latin_got[0]!r} does not match requested {want_val!r}")
    return reasons


def verify_download_sha256(sid: str) -> str:
    """Verify SHA-256 sidecar of a saved View Patta / A-Register PDF if present and return hex digest."""
    path = download_path(sid)
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    sidecar = path + ".sha256"
    if os.path.exists(sidecar):
        with open(sidecar, encoding="utf-8") as sf:
            expected = sf.read().strip().lower()
        if expected and digest != expected:
            raise FetchError("Saved record PDF SHA-256 integrity check failed on disk.", 500)
    return digest


def _save_result(state: dict, sid: str, page, table_html: str | None, raw_text: str,
                 pdf_title: str = "Patta / Chitta Record") -> dict:
    """Save the record as a PDF and verify SHA-256; track whether bytes came verbatim from portal PDF."""
    captured = state.get("captured", {})
    screenshot_path = os.path.join(DOWNLOAD_DIR, f"{sid}.png")
    try:
        page.screenshot(path=screenshot_path, full_page=True)
    except Exception as e:
        screenshot_path = None
        print(f"[view-patta] could not capture screenshot: {e}")
    pdf_path = download_path(sid)
    try:
        is_original = bool(captured.get("body") and captured.get("content_type", "").startswith("application/pdf"))
        if is_original:
            raw_bytes = captured["body"]
            sha256_orig = hashlib.sha256(raw_bytes).hexdigest()
            with open(pdf_path, "wb") as f:
                f.write(raw_bytes)
            with open(pdf_path, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != sha256_orig:
                    raise FetchError("Original government PDF SHA-256 verification failed after saving.", 500)
            size_bytes = len(raw_bytes)
        else:
            _generate_result_pdf(state["playwright"], table_html, raw_text, screenshot_path, pdf_path,
                                 pdf_title=pdf_title)
            with open(pdf_path, "rb") as f:
                data = f.read()
            sha256_orig = hashlib.sha256(data).hexdigest()
            size_bytes = len(data)
        with open(pdf_path + ".sha256", "w", encoding="utf-8") as sf:
            sf.write(sha256_orig)
        print(f"[view-patta] result PDF saved to {pdf_path} (original={is_original}, sha256={sha256_orig[:12]}...)")
        return {
            "pdf_available": True,
            "original_pdf": is_original,
            "sha256": sha256_orig,
            "bytes": size_bytes,
        }
    except Exception as e:
        print(f"[view-patta] could not generate result PDF: {e}")
        return {"pdf_available": False, "original_pdf": False, "sha256": "", "bytes": 0}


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
    parsed_fields, parsed_rows = parse_html_table(table_html) if table_html else ({}, [])
    mismatch_reasons = _verify_eservices_match(state, raw_text, parsed_fields, parsed_rows)
    if mismatch_reasons:
        msg = (
            f"eservices.tn.gov.in returned a mismatched {record_label} record "
            f"({'; '.join(mismatch_reasons)}); skipped saving documents."
        )
        print(f"[view-patta] parcel mismatch rejected: {msg}")
        return {
            "status": "mismatch",
            "mismatch": True,
            "mismatch_reasons": mismatch_reasons,
            "message": msg,
            "pdf_available": False,
            "original_pdf": False,
        }

    saved = _save_result(state, sid, result_page, table_html, raw_text, pdf_title=pdf_title)
    summary = uploads.patta_summary(raw_text, parsed_rows)
    owners = uploads.owners_from_rows(parsed_rows)
    return {
        "status": "success",
        "source": "Tamil Nadu e-Services (eservices.tn.gov.in)",
        "raw_text": raw_text,
        "table_html": table_html,
        "fields": parsed_fields,
        "rows": parsed_rows,
        "owners": owners,
        "parsed": summary,
        "pdf_available": saved["pdf_available"],
        "original_pdf": saved["original_pdf"],
        "sha256": saved["sha256"],
        "bytes": saved["bytes"],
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


def poll(state: dict, sid: str,
         record_label: str = "Patta / Chitta", pdf_title: str = "Patta / Chitta Record") -> dict:
    """Passively check the popped-out eservices window after human verification; re-hide once verified or done."""
    page = state.get("page")
    if page is None or page.is_closed():
        return {"status": "closed", "message": "The eservices browser window was closed before the Patta record was fetched."}

    context = page.context
    dialogs = state.setdefault("dialogs", [])
    seen = state.get("seen_dialogs", 0)

    # 1. Check any alert / SweetAlert error raised while user interacted with the window.
    swal = eservices_shared.read_and_dismiss_swal(page)
    if swal:
        dialogs.append(swal)
    after = [m for m in dialogs[seen:] if m and m.strip() and not OTP_OK_RE.search(m)]
    if after:
        state["seen_dialogs"] = len(dialogs)
        eservices_shared.set_window_state(page, "minimized")
        return {"status": "failed", "message": f"eservices.tn.gov.in says: {after[-1]}"}

    # 2. Check if a PDF asset or popup result tab arrived.
    captured = state.get("captured") or {}
    if captured.get("body") and captured.get("content_type", "").startswith("application/pdf"):
        eservices_shared.set_window_state(page, "minimized")
        raw_text = (page.locator("body").inner_text() or "") if not page.is_closed() else ""
        return _finish_result(state, sid, page, raw_text, dialogs, seen,
                              record_label=record_label, pdf_title=pdf_title)

    baseline_pages = state.get("baseline_pages", 1)
    if len(context.pages) > baseline_pages:
        cand = context.pages[-1]
        try:
            cand.wait_for_load_state("domcontentloaded", timeout=3000)
            txt = (cand.locator("body").inner_text() or "").strip()
            if len(txt) > 30:
                eservices_shared.set_window_state(page, "minimized")
                return _finish_result(state, sid, cand, txt, dialogs, seen,
                                      record_label=record_label, pdf_title=pdf_title)
        except Exception:
            pass

    # 3. Check if a Patta / Chitta table already rendered in the same page.
    try:
        raw_text = page.locator("body").inner_text() or ""
    except Exception:
        raw_text = ""
    match_key = state.get("match_key") or state.get("patta_no", "")
    form_still_open = False
    try:
        form_still_open = bool(page.locator(SURVEY_INPUT).first.is_visible() or page.locator(PATTA_INPUT).first.is_visible())
    except Exception:
        pass
    if raw_text and (not form_still_open or len(raw_text.strip()) > state.get("baseline_text_len", 0) + 120):
        table_html = _find_result_table(page, match_key, len(raw_text))
        if table_html:
            eservices_shared.set_window_state(page, "minimized")
            return _finish_result(state, sid, page, raw_text, dialogs, seen,
                                  record_label=record_label, pdf_title=pdf_title)

    # 4. Check if OTP input appeared (e.g. user clicked Get OTP in the popped-out window).
    try:
        otp_visible = bool(page.locator(OTP_INPUT).first.is_visible())
    except Exception:
        otp_visible = False
    if otp_visible and not state.get("had_otp_box"):
        state["had_otp_box"] = True
        eservices_shared.set_window_state(page, "minimized")
        return {
            "status": "otp_sent",
            "otp_confirmed": True,
            "message": "Human verification complete. Enter the OTP sent to your mobile.",
        }

    # 5. If 'I'm a human' just became verified, hide the browser again and continue the flow.
    hv = _inspect_human_verify(page)
    if hv["verified"] and not state.get("post_verify_acted"):
        state["post_verify_acted"] = True
        eservices_shared.set_window_state(page, "minimized")
        page.wait_for_timeout(400)

        try:
            mob_box = page.locator(MOBILE_INPUT).first
            mob_vis = bool(mob_box.count() and mob_box.is_visible())
        except Exception:
            mob_vis = False
        if mob_vis:
            mobile_no = (state.get("mobile_no") or "").strip()
            if re.fullmatch(r"\d{10}", mobile_no):
                state["otp_note"] = eservices_shared.send_otp(page, mobile_no, dialogs)
                return {"status": "otp_sent", **(state.get("otp_note") or {})}
            return {
                "status": "filled",
                "message": "Human verification complete. Enter your 10-digit mobile number and press Get OTP.",
            }

        sub_btn = _submit_button(page)
        try:
            sub_vis = bool(sub_btn.count() and sub_btn.is_visible())
        except Exception:
            sub_vis = False
        if sub_vis:
            result_page, res_text, sub_seen = _wait_for_result(page, dialogs)
            return _finish_result(state, sid, result_page, res_text, dialogs, sub_seen,
                                  record_label=record_label, pdf_title=pdf_title)

        return {"status": "waiting", "message": "Human verification complete — waiting for the portal…"}

    return {"status": "waiting", "message": "Complete 'I'm a human' in the opened browser window…"}


def download_path(sid: str) -> str:
    return os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")
