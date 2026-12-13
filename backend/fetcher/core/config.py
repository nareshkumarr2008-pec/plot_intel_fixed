import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in ("false", "0", "no", "")


# Servers have no display; set PLAYWRIGHT_HEADLESS=false only to watch a flow while debugging.
PLAYWRIGHT_HEADLESS = _env_bool("PLAYWRIGHT_HEADLESS", default=True)

# Selenium (used for TSLR retrieval) always runs headless unless explicitly overridden.
SELENIUM_HEADLESS = _env_bool("SELENIUM_HEADLESS", default=True)
TSLR_ENGINE = (os.environ.get("TSLR_ENGINE", "selenium").strip().lower() or "selenium")
# Relaying eservices.tn.gov.in first-party CAPTCHA images requires documented government authorisation.
TSLR_CAPTCHA_RELAY_AUTHORIZED = _env_bool("TSLR_CAPTCHA_RELAY_AUTHORIZED", default=False)
TSLR_GOV_AUTH_REF = os.environ.get("TSLR_GOV_AUTH_REF", "").strip()

# eservices.tn.gov.in has served an expired TLS certificate; set false once the portal fixes it.
ESERVICES_IGNORE_TLS = _env_bool("ESERVICES_IGNORE_TLS", default=True)


# The browser the plain-HTTP portal clients (guideline value, eservices lists, Waqf) say they are. Portals refuse
# requests without a browser user-agent; set FETCH_USER_AGENT to a current Chrome string if one starts refusing.
BROWSER_UA = os.environ.get("FETCH_USER_AGENT", "").strip() or (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")

TNREGINET_PROXY_ORIGIN = os.environ.get("TNREGINET_PROXY_ORIGIN", "").strip().rstrip("/")

if TNREGINET_PROXY_ORIGIN and not TNREGINET_PROXY_ORIGIN.startswith(("http://", "https://")):
    raise RuntimeError(
        f"TNREGINET_PROXY_ORIGIN must start with http:// or https:// (got {TNREGINET_PROXY_ORIGIN!r})"
    )
