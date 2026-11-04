import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in ("false", "0", "no", "")


# Whether Playwright browsers launch headless (no visible window) or headed.
# Defaults to headless (True) - required for any real server deployment (a
# typical Linux server/container has no display, so headless=False crashes
# on launch there), and it also means nobody running this service locally
# gets a Chromium window popping up and stealing focus on every search.
#
# Set PLAYWRIGHT_HEADLESS=false in .env to watch a flow live while debugging
# a tricky selector/timing issue (captcha rendering, OTP dialog auto-dismiss,
# date-field quirks, etc) - that's the only reason the EC/VPTax/View Patta/
# FMB/TSLR flows were ever launched headed in the first place.
PLAYWRIGHT_HEADLESS = _env_bool("PLAYWRIGHT_HEADLESS", default=True)


# eservices.tn.gov.in's TLS certificate has been expired (ERR_CERT_DATE_INVALID); Patta/FMB fail
# without this. Defaults to True so it works out of the box; set false once the site is fixed.
ESERVICES_IGNORE_TLS = _env_bool("ESERVICES_IGNORE_TLS", default=True)


TNREGINET_PROXY_ORIGIN = os.environ.get("TNREGINET_PROXY_ORIGIN", "").strip().rstrip("/")

if TNREGINET_PROXY_ORIGIN and not TNREGINET_PROXY_ORIGIN.startswith(("http://", "https://")):
    raise RuntimeError(
        f"TNREGINET_PROXY_ORIGIN must start with http:// or https:// (got {TNREGINET_PROXY_ORIGIN!r})"
    )
