import os
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError
from services import eservices_shared

ESERVICES_URL = "https://eservices.tn.gov.in/eservicesnew/index.html"
FMB_LINK_TEXT = "FMB Sketch - (Rural / Natham)"

RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "downloads", "fmb")
os.makedirs(RESULTS_DIR, exist_ok=True)

REQUIRED_FIELDS = ["district", "taluk", "village", "survey_no", "mobile_no"]


def get_hierarchy() -> dict:
    return eservices_shared.get_hierarchy()


def get_villages(district: str, taluk: str) -> list[dict]:
    return eservices_shared.get_villages(FMB_LINK_TEXT, district, taluk)


def _select_when_ready(select_locator, label_text: str, timeout: int = 15000) -> None:
    escaped = re.escape(label_text.strip())
    option_locator = select_locator.locator("option").filter(has_text=re.compile(escaped, re.IGNORECASE))
    option_locator.first.wait_for(state="attached", timeout=timeout)
    exact_text = option_locator.first.inner_text().strip()
    select_locator.select_option(label=exact_text)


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

    def _capture_pdf_response(response) -> None:
        if "FMBMapService.jsp" in response.url and response.status == 200:
            try:
                captured["body"] = response.body()
            except Exception as e:
                captured["error"] = str(e)

    try:
        pw = sync_playwright().start()
        browser = eservices_shared.launch_browser(pw, PLAYWRIGHT_HEADLESS)
        # eservices.tn.gov.in's TLS certificate is currently outside its
        # valid date range (ERR_CERT_DATE_INVALID) - confirmed live.
        context = browser.new_context(ignore_https_errors=ESERVICES_IGNORE_TLS)
        eservices_shared.be_gentle(context)
        context.on("response", _capture_pdf_response)
        page = context.new_page()
    except Exception as e:
        raise FetchError(f"Could not launch browser: {e}", 500)

    state["playwright"] = pw
    state["browser"] = browser
    state["context"] = context
    state["page"] = page
    state["captured"] = captured
    state["district"] = district
    state["taluk"] = taluk
    state["village"] = village
    state["survey_no"] = survey_no

    page.on("dialog", lambda dialog: dialog.dismiss())

    try:
        page.goto(ESERVICES_URL, timeout=60000)
        form_page = eservices_shared.open_form(context, page, FMB_LINK_TEXT)   # same tab or new tab
        if form_page is not page:                       # new tab: it needs the alert handler too
            form_page.on("dialog", lambda dialog: dialog.dismiss())
        page = form_page
        state["page"] = page

        district_select = page.locator("#districtCode")
        taluk_select = page.locator("#talukCode")
        village_select = page.locator("#villageCode")

        try:
            # lists are filled by AJAX after the form appears (confirmed live) – wait for them
            eservices_shared.fill_location(page, payload)   # real dropdowns, by code then name
        except PlaywrightTimeoutError:
            raise FetchError(
                f"Could not find a dropdown option matching one of "
                f"district='{district}', taluk='{taluk}', village='{village}'. "
                f"Check the exact spelling on eservices.tn.gov.in's dropdowns.",
                400,
            )

        page.locator("#surveyNo").fill(survey_no)

        subdiv_select = page.locator("#subdivNo")
        try:
            subdiv_select.locator("option").first.wait_for(state="attached", timeout=10000)
        except PlaywrightTimeoutError:
            pass
        page.wait_for_timeout(500)

        if subdiv_no in ("", "-", None):
            subdiv_select.select_option("-")
        else:
            try:
                subdiv_select.select_option(value=subdiv_no)
            except Exception:
                try:
                    subdiv_select.select_option(label=subdiv_no)
                except Exception:
                    subdiv_select.select_option("-")

        if not mobile_no:
            print("[fmb] form filled - waiting for the mobile number", flush=True)
            return {"status": "filled"}
        eservices_shared.send_otp(page, mobile_no)
    except FetchError:
        raise
    except Exception as e:
        path = eservices_shared.save_debug([page], "fmb_fill_failed")
        raise FetchError(f"Failed while filling form: {e} (debug: {path})", 500)

    return {"status": "otp_sent"}


def send_otp(state: dict, mobile_no: str) -> dict:
    try:
        eservices_shared.send_otp(state["page"], mobile_no)
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Could not request the OTP: {e}", 500)
    return {"status": "otp_sent"}


def submit_otp(state: dict, otp_text: str) -> dict:
    page = state["page"]
    captured = state["captured"]

    try:
        page.get_by_role("textbox", name="OTP(6 digit)").fill(otp_text)
        page.get_by_role("button", name="Confirm OTP").click()
        page.wait_for_timeout(1500)

        with page.expect_popup() as popup_info:
            page.get_by_role("button", name="Submit").click()
        popup = popup_info.value
        popup.wait_for_load_state("load", timeout=20000)
        popup.wait_for_timeout(2000)
        popup.close()

        if "body" not in captured:
            raise FetchError(
                captured.get(
                    "error",
                    "Could not capture the PDF response over the network. "
                    "The result page may use a different request pattern than expected.",
                ),
                502,
            )

        filename = f"FMB_{state['district']}_{state['taluk']}_{state['village']}_{state['survey_no']}.pdf".replace(" ", "_")
        filepath = os.path.join(RESULTS_DIR, filename)
        with open(filepath, "wb") as f:
            f.write(captured["body"])

        return {"status": "success", "pdf_url": f"/api/fmb/results/{filename}"}
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Failed while submitting OTP: {e}", 500)


def result_path(filename: str) -> str:
    return os.path.join(RESULTS_DIR, filename)