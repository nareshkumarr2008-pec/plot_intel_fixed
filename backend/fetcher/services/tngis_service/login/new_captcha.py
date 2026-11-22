from ..browser.ensure_browser import _ensure_browser
from .captcha_image import _captcha_image


def new_captcha():
    page = _ensure_browser()
    for t in ("refresh", "reload"):
        try:
            page.locator(f"[title*='{t}' i], [aria-label*='{t}' i], .fa-refresh, .fa-rotate-right, .bi-arrow-clockwise").first.click(timeout=2000)
            break
        except Exception:
            pass
    page.wait_for_timeout(800)
    return {"status": "captcha", "captcha_image_base64": _captcha_image(page)}
