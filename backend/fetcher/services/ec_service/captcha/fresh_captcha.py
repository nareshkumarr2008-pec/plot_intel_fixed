import base64

from ..portal_selectors import CAPTCHA_IMAGE, CAPTCHA_INPUT


def _fresh_captcha_b64(page, clear_first: bool = False) -> str:
    """Base64 PNG of the (new) captcha image, or "" if it never shows up.
    With clear_first the captcha text box is emptied beforehand."""
    try:
        if clear_first:
            page.locator(CAPTCHA_INPUT).fill("")
        cap = page.locator(CAPTCHA_IMAGE)
        cap.wait_for(state="visible", timeout=8000)
        return base64.b64encode(cap.screenshot()).decode("utf-8")
    except Exception:
        return ""
