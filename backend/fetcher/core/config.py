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

# eservices.tn.gov.in has served an expired TLS certificate; set false once the portal fixes it.
ESERVICES_IGNORE_TLS = _env_bool("ESERVICES_IGNORE_TLS", default=True)


TNREGINET_PROXY_ORIGIN = os.environ.get("TNREGINET_PROXY_ORIGIN", "").strip().rstrip("/")

if TNREGINET_PROXY_ORIGIN and not TNREGINET_PROXY_ORIGIN.startswith(("http://", "https://")):
    raise RuntimeError(
        f"TNREGINET_PROXY_ORIGIN must start with http:// or https:// (got {TNREGINET_PROXY_ORIGIN!r})"
    )
