import os

from .paths import DEBUG_DIR


def _save_debug_screenshot(page, label: str) -> str:
    debug_path = os.path.join(DEBUG_DIR, f"ec_{label}.png")
    try:
        page.screenshot(path=debug_path, full_page=True)
    except Exception:
        pass
    return debug_path
