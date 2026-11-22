"""launch_browser: installed Google Chrome if present, else Playwright Chromium."""
import os


CHANNEL = os.environ.get("PLAYWRIGHT_CHANNEL", "chrome").strip()   # "chrome" = your installed Google Chrome


def launch_browser(pw, headless: bool):
    """Use the installed Google Chrome if present (it loads eservices fine for you);
    otherwise Playwright's bundled Chromium."""
    if CHANNEL and CHANNEL.lower() not in ("chromium", "none"):
        try:
            b = pw.chromium.launch(channel=CHANNEL, headless=headless, slow_mo=200)
            print(f"[eservices] browser: installed {CHANNEL}", flush=True)
            return b
        except Exception as e:
            print(f"[eservices] {CHANNEL} not available ({str(e).splitlines()[0]}); using Playwright Chromium", flush=True)
    return pw.chromium.launch(headless=headless, slow_mo=200)
