"""launch_browser: installed Google Chrome if present, else Playwright Chromium."""
import os
import sys

from playwright.sync_api import Browser, Playwright

from core.browser import chromium_launch_args

SLOW_MO = int(os.environ.get("PLAYWRIGHT_SLOW_MO", "200"))
CHANNEL = os.environ.get("PLAYWRIGHT_CHANNEL", "chrome").strip()


def can_show_browser() -> bool:
    """Return True when the host environment has a desktop display to pop out a browser window."""
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def set_window_state(page, window_state: str = "normal") -> bool:
    """Minimize ('minimized') or restore ('normal') a headed Chromium window via CDP; no-op if unsupported."""
    if page is None:
        return False
    try:
        cdp = page.context.new_cdp_session(page)
        try:
            win_id = cdp.send("Browser.getWindowForTarget").get("windowId")
            if win_id is not None:
                cdp.send("Browser.setWindowBounds", {
                    "windowId": win_id,
                    "bounds": {"windowState": window_state},
                })
        finally:
            try:
                cdp.detach()
            except Exception:
                pass
        if window_state == "normal":
            page.bring_to_front()
        return True
    except Exception:
        return False


def launch_browser(pw: Playwright, headless: bool, hosts: tuple[str, ...] = ("eservices.tn.gov.in", "tngis.tn.gov.in")) -> Browser:
    """Prefer the installed Google Chrome, which loads eservices more reliably than bundled Chromium."""
    slow_mo = 0 if headless else SLOW_MO
    args = chromium_launch_args(*hosts)
    if CHANNEL and CHANNEL.lower() not in ("chromium", "none"):
        try:
            browser = pw.chromium.launch(channel=CHANNEL, headless=headless, slow_mo=slow_mo, args=args)
            print(f"[eservices] browser: installed {CHANNEL}", flush=True)
            return browser
        except Exception as e:
            print(f"[eservices] {CHANNEL} not available ({str(e).splitlines()[0]}); using Playwright Chromium",
                  flush=True)
    return pw.chromium.launch(headless=headless, slow_mo=slow_mo, args=args)
