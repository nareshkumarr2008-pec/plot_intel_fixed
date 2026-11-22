import time

from ..state import S


def _capture(resp):
    """Keep the biggest PDF / image the viewer downloads (FMB sketch, Patta view)."""
    try:
        ct = (resp.headers.get("content-type") or "").lower()
        if resp.status == 200 and (ct.startswith("application/pdf") or ct.startswith("image/")) and "captcha" not in resp.url.lower():
            body = resp.body()
            if len(body) > 5000:
                S["captured"][resp.url] = (ct, body, time.time())
    except Exception:
        pass
