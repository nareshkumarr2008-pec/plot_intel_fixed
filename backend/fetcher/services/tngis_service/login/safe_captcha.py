from core.errors import FetchError

from .captcha_image import _captcha_image


def _safe_captcha(page):
    try:
        try:
            ref = page.locator("#publicRefreshCaptcha").first
            if ref.count() and ref.is_visible():
                ref.click(timeout=2000)
                page.wait_for_timeout(400)
        except Exception:
            pass
        return _captcha_image(page)
    except FetchError:
        return ""
