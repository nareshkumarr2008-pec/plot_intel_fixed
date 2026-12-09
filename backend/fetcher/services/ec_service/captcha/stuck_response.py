from ..save_debug_screenshot import _save_debug_screenshot
from .fresh_captcha import _fresh_captcha_b64


def _ui_message(portal_says: str, has_messages: bool, has_new_captcha: bool) -> str:
    if has_messages and "captcha" in portal_says.lower():
        if has_new_captcha:
            return "Incorrect captcha. Please enter the new characters shown above."
        return "Incorrect captcha. Please click Get captcha to try again."
    if not has_messages:
        return "TNREGINET did not return a result. Please try again."
    clean = portal_says.rstrip(".")
    return f"TNREGINET: {clean}."


def _stuck_response(page, messages: list) -> dict:
    """No result link and no usable answer: report a clean message, with a new captcha if the form remains."""
    unique = list(dict.fromkeys(m.strip() for m in messages if m and m.strip()))
    portal_says = " | ".join(unique) or "no message"
    debug_path = _save_debug_screenshot(page, "stuck_after_search")
    print(f"[ec] no result after search. URL={page.url} portal says: {portal_says} (screenshot: {debug_path})", flush=True)
    new_captcha = _fresh_captcha_b64(page)
    return {
        "status": "retry" if new_captcha else "error",
        "message": _ui_message(portal_says, bool(unique), bool(new_captcha)),
        "captcha_image_base64": new_captcha,
    }
