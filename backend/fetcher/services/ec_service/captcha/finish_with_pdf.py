import os

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from ..paths import DOWNLOAD_DIR
from ..portal_selectors import OK_BUTTON_TEXT
from ..result.grab_ec_pdf import _grab_ec_pdf
from .capture_result_page import _capture_result_page


def _finish_with_pdf(page, context, sid: str) -> dict:
    """The search worked: keep a picture of the result page, then try to save
    the EC PDF (falling back to the result page if that fails)."""
    download_link = page.locator("a[data-ecdl]").first

    # The search worked. Always keep a picture of TNREGINET's result page,
    # so the map can show something even if the PDF can't be captured.
    result_shot, result_text = _capture_result_page(page)

    pdf_path = os.path.join(DOWNLOAD_DIR, f"{sid}.pdf")
    try:
        how = _grab_ec_pdf(page, context, download_link, pdf_path, wait_s=25)
        print(f"[ec] EC saved ({how}) -> {pdf_path}", flush=True)
    except FetchError as e:
        # Not fatal any more: show the result page instead of a 502.
        print(f"[ec] PDF not captured, showing result page instead: {e.message if hasattr(e, 'message') else e}", flush=True)
        return {
            "status": "success",
            "pdf": False,
            "result_image_base64": result_shot,
            "result_text": result_text,
            "message": "EC search worked on TNREGINET. The PDF could not be captured yet, so this is the result page.",
        }

    try:
        page.get_by_role("button", name=OK_BUTTON_TEXT).click(timeout=4000)
    except PlaywrightTimeoutError:
        pass

    return {"status": "success", "pdf": True, "download_url": f"/api/ec/download/{sid}",
            "result_image_base64": result_shot, "result_text": result_text}
