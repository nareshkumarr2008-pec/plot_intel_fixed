import base64
import hashlib
import json
import os
import re
import urllib.parse

from core.errors import FetchError
from services import eservices_shared
from services.view_patta_service import fill_place

FMB_LINK_TEXT = "FMB Sketch - (Rural / Natham)"
OTP_OK_RE = re.compile(r"verified|success", re.I)
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "fmb")
os.makedirs(RESULTS_DIR, exist_ok=True)

REQUIRED_FIELDS = ["district", "taluk", "village", "survey_no", "mobile_no"]

send_otp = eservices_shared.request_otp


def get_hierarchy() -> dict:
    return eservices_shared.get_hierarchy()


def get_villages(district: str, taluk: str) -> list[dict]:
    return eservices_shared.get_villages(FMB_LINK_TEXT, district, taluk)


def start_search(state: dict, payload: dict) -> dict:
    district = payload.get("district", "")
    taluk = payload.get("taluk", "")
    village = payload.get("village", "")
    survey_no = payload.get("survey_no", "")
    subdiv_no = payload.get("subdiv_no", "-")
    mobile_no = payload.get("mobile_no", "")

    if not all([district, taluk, village, survey_no]):
        raise FetchError("district, taluk, village and survey_no are all required", 400)

    captured: dict = {}

    def capture_sketch(response) -> None:
        url = response.url or ""
        ct = (response.headers.get("content-type") or "").lower()
        if response.status != 200:
            return
        if "FMBMapServicePDF" in url:
            try:
                data = json.loads(response.text())
                if isinstance(data, dict) and data.get("success"):
                    pdf = base64.b64decode(data["success"])
                    if pdf.startswith(b"%PDF"):
                        print(f"[fmb] captured {len(pdf)} PDF bytes from FMBMapServicePDF", flush=True)
                        captured["body"] = pdf
                        captured["content_type"] = "application/pdf"
                elif isinstance(data, dict) and data.get("error"):
                    captured["error"] = f"collabland-tn.gov.in says: {data['error']}"
            except Exception as e:
                captured.setdefault("error", str(e))
            return
        if "application/pdf" in ct or "FMBReportToken" in url:
            try:
                body = response.body()
                if body.startswith(b"%PDF") or "application/pdf" in ct:
                    print(f"[fmb] captured {len(body)} bytes ({ct}) from {url.split('?', 1)[0]}", flush=True)
                    captured["body"] = body
                    captured["content_type"] = ct
            except Exception as e:
                captured.setdefault("error", str(e))

    state.update(captured=captured, district=district, taluk=taluk, village=village, survey_no=survey_no)
    try:
        page = eservices_shared.open_eservices_form(state, FMB_LINK_TEXT, "fmb", capture_sketch)
        fill_place(page, payload)
        if payload.get("natham"):
            natham_cb = page.locator("input[name='landtype_f']").first
            if natham_cb.count() and not natham_cb.is_checked():
                natham_cb.check()
        dialogs = state["dialogs"]
        dialogs.clear()                                  # only messages from this form fill count
        eservices_shared.fill_survey_and_subdivision(page, survey_no, "" if subdiv_no in (None, "-") else subdiv_no,
                                                     dialogs)
        if not mobile_no:
            print("[fmb] form filled - waiting for the mobile number", flush=True)
            return {"status": "filled"}
        state["otp_note"] = eservices_shared.send_otp(page, mobile_no, dialogs)
    except FetchError:
        raise
    except Exception as e:
        path = eservices_shared.save_debug([state["page"]] if state.get("page") else [], "fmb_fill_failed")
        print(f"[fmb] fill failed: {e}; debug={path}", flush=True)
        raise FetchError(f"eservices.tn.gov.in: could not fill the FMB Sketch form: {e}", 500)

    return {"status": "otp_sent", **(state.get("otp_note") or {})}


def result_filename(state: dict) -> str:
    """File name for the sketch; place names and survey numbers can hold '/' or spaces."""
    stem = "_".join(str(state[k]) for k in ("district", "taluk", "village", "survey_no"))
    return f"FMB_{SAFE_NAME_RE.sub('_', stem)}.pdf"


def _click_fmb_submit(page) -> None:
    """Click the ViewChitta #fin_sub_btn or legacy Submit button."""
    submit = page.locator("#fin_sub_btn").first
    if not submit.count():
        submit = page.get_by_role("button", name=re.compile(r"^\s*Submit\s*$", re.I)).first
    submit.wait_for(state="visible", timeout=10000)
    submit.click()
    print("[fmb] Submit clicked - waiting for FMB sketch", flush=True)


def _extract_pdf_from_popup(popup, captured: dict) -> bool:
    """Check #PDFReport inside Collabland FMBMapService.jsp for embedded base64 PDF or error text."""
    try:
        embed = popup.locator("#PDFReport embed[src*='base64,']").first
        if embed.count():
            src = embed.get_attribute("src") or ""
            b64 = urllib.parse.unquote(src.split("base64,", 1)[1])
            pdf = base64.b64decode(b64)
            if pdf.startswith(b"%PDF"):
                print(f"[fmb] extracted {len(pdf)} PDF bytes from popup embed", flush=True)
                captured["body"] = pdf
                return True
        rep = popup.locator("#PDFReport").first
        if rep.count() and rep.is_visible():
            rep_txt = (rep.inner_text() or "").strip()
            if rep_txt and "LOADING" not in rep_txt.upper():
                captured["error"] = f"collabland-tn.gov.in says: {rep_txt}"
                return True
    except Exception:
        pass
    return False


def _capture_popup_sketch(popup, captured: dict) -> None:
    """Wait for the FMB popup tab (and its FMBMapServicePDF AJAX call) to produce a PDF or error."""
    try:
        popup.wait_for_load_state("domcontentloaded", timeout=20000)
        for _ in range(50):
            if "body" in captured or "error" in captured:
                break
            if _extract_pdf_from_popup(popup, captured):
                break
            popup.wait_for_timeout(500)
        if "body" not in captured and "error" not in captured:
            txt = (popup.locator("body").inner_text() or "").strip()
            if "error" in txt.lower() and "resource was not found" in txt.lower():
                captured["error"] = "collabland-tn.gov.in could not generate the FMB sketch for this survey."
    except Exception as e:
        captured.setdefault("error", str(e))
    finally:
        try:
            popup.close()
        except Exception:
            pass


def submit_otp(state: dict, otp_text: str) -> dict:
    page = state["page"]
    captured = state["captured"]
    dialogs = state.setdefault("dialogs", [])
    try:
        reply = eservices_shared.confirm_otp(page, otp_text, dialogs)
        if reply and not OTP_OK_RE.search(reply):
            return {"status": "failed", "message": f"eservices.tn.gov.in says: {reply}"}

        context = page.context
        before_pages = len(context.pages)
        seen = len(dialogs)

        def on_download(dl) -> None:
            try:
                dl_path = dl.path()
                if dl_path and os.path.exists(dl_path):
                    with open(dl_path, "rb") as f:
                        captured["body"] = f.read()
            except Exception as e:
                captured.setdefault("error", str(e))

        context.on("download", on_download)
        _click_fmb_submit(page)

        for _ in range(70):
            page.wait_for_timeout(500)
            new_dialogs = [m for m in dialogs[seen:] if m and m.strip() and not OTP_OK_RE.search(m)]
            if new_dialogs:
                return {"status": "failed", "message": f"eservices.tn.gov.in says: {new_dialogs[-1]}"}
            swal = eservices_shared.read_and_dismiss_swal(page)
            if swal and not OTP_OK_RE.search(swal):
                return {"status": "failed", "message": f"eservices.tn.gov.in says: {swal}"}
            if len(context.pages) > before_pages:
                _capture_popup_sketch(context.pages[-1], captured)
                break
            if "body" in captured:
                break

        if "body" not in captured:
            raise FetchError(captured.get("error", "eservices.tn.gov.in did not send the FMB sketch PDF."), 502)

        raw_bytes = captured["body"]
        sha256_orig = hashlib.sha256(raw_bytes).hexdigest()
        filename = result_filename(state)
        out_path = os.path.join(RESULTS_DIR, filename)
        with open(out_path, "wb") as f:
            f.write(raw_bytes)
        with open(out_path, "rb") as f:
            sha256_disk = hashlib.sha256(f.read()).hexdigest()
        if sha256_disk != sha256_orig:
            raise FetchError("FMB sketch SHA-256 integrity verification failed after saving.", 500)
        with open(out_path + ".sha256", "w", encoding="utf-8") as sf:
            sf.write(sha256_orig)
        return {
            "status": "success",
            "pdf_url": f"/api/fmb/results/{filename}",
            "sha256": sha256_orig,
            "bytes": len(raw_bytes),
        }
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"eservices.tn.gov.in: could not submit the OTP for the FMB sketch: {e}", 500)


def result_path(filename: str) -> str:
    """Path of a saved sketch, or '' for a name that is not a plain file name."""
    if not filename or SAFE_NAME_RE.search(filename) or filename.startswith("."):
        return ""
    return os.path.join(RESULTS_DIR, filename)


def verify_result_sha256(filename: str) -> str:
    """Return SHA-256 hex digest of saved FMB sketch after verifying against sidecar if present."""
    path = result_path(filename)
    if not path or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    sidecar = path + ".sha256"
    if os.path.exists(sidecar):
        with open(sidecar, encoding="utf-8") as sf:
            expected = sf.read().strip().lower()
        if expected and digest != expected:
            raise FetchError("FMB sketch SHA-256 integrity check failed on disk.", 500)
    return digest
