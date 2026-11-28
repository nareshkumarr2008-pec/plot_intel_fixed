import time

from ..state import S

MAX_CAPTURED = 20
MIN_BYTES = 5000


def _capture(resp) -> None:
    """Keep the PDFs and images the viewer downloads (FMB sketch, Patta view), newest MAX_CAPTURED only."""
    try:
        ct = (resp.headers.get("content-type") or "").lower()
        if resp.status == 200 and (ct.startswith("application/pdf") or ct.startswith("image/")) \
                and "captcha" not in resp.url.lower():
            body = resp.body()
            if len(body) > MIN_BYTES:
                captured = S["captured"]
                captured.pop(resp.url, None)
                captured[resp.url] = (ct, body, time.time())
                # Map tiles are images too; without a cap they pile up for the life of the login.
                while len(captured) > MAX_CAPTURED:
                    captured.pop(next(iter(captured)))
    except Exception:
        pass
