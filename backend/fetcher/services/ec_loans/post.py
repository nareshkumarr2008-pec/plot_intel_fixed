"""_post: JSON POST with retries for the AI providers."""
import json
import time
import urllib.error
import urllib.request

from core.errors import FetchError


def _post(url: str, body: dict, headers: dict, tries: int = 4) -> dict:
    data = json.dumps(body).encode()
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 503, 529) and attempt < tries - 1:
                wait = int(e.headers.get("retry-after") or 0) or 8 * (attempt + 1)
                print(f"[ai] busy ({e.code}), waiting {wait}s", flush=True)
                time.sleep(min(wait, 30))
                continue
            busy = e.code in (429, 500, 503, 529)
            raise FetchError(f"AI {'busy' if busy else 'request failed'} ({e.code}): {detail}", 503 if busy else 502)
        except urllib.error.URLError as e:
            raise FetchError(f"AI not reachable: {e.reason}", 502)
    raise FetchError("AI stayed busy. Try again in a minute.", 503)
