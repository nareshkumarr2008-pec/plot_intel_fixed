"""Forwards /api/docs/<kind>/<endpoint> from the map server to the document fetcher (FETCHER_URL).

The browser never calls the fetcher directly. Only the endpoints listed in ALLOWED, plus the id-checked
download and result paths, are forwarded; everything else is rejected.
"""
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request

FETCHER_URL = os.environ.get("FETCHER_URL", "http://127.0.0.1:8001").rstrip("/")
PREFIX = {"ec": "/api/ec", "patta": "/api/view-patta", "fmb": "/api/fmb", "report": "/api/report", "upload": "/api/upload",
          "areg": "/api/a-register", "tslr": "/api/tslr", "waqf": "/api/waqf", "tngis": "/api/tngis",
          "guideline": "/api/guideline", "ecourts": "/api/ecourts", "rera-cmda": "/api/rera-cmda"}
ALLOWED = {
    "report": {("POST", "summary")},
    "upload": {("POST", "file")},
    "ec": {("GET", "hierarchy"), ("GET", "villages"), ("GET", "document-sros"), ("GET", "find-village"),
           ("GET", "other-offices"), ("POST", "start-search"), ("POST", "submit-captcha"), ("POST", "loans-joined")},
    "fmb": {("GET", "hierarchy"), ("GET", "villages"),
            ("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "patta": {("GET", "hierarchy"), ("GET", "villages"), ("GET", "subdivisions"),
              ("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp"), ("POST", "submit-captcha"),
              ("POST", "poll"), ("POST", "cancel")},
    "areg": {("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp"), ("POST", "submit-captcha")},
    "tslr": {("POST", "start-search"), ("POST", "choose"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "waqf": {("POST", "start"), ("POST", "captcha"), ("POST", "search")},
    "tngis": {("GET", "status"), ("POST", "login"), ("POST", "captcha"), ("POST", "submit-login"),
              ("POST", "lookup"), ("POST", "survey-subdivisions-geom"), ("POST", "logout"),
              ("POST", "register/start"), ("POST", "register/captcha"), ("POST", "register/step1"),
              ("POST", "register/step2"), ("POST", "register/back"), ("POST", "register/send-otp"),
              ("POST", "register/verify-otp"), ("POST", "register/complete")},
    "guideline": {("POST", "lookup"), ("GET", "rates")},
    "ecourts": {("POST", "start"), ("POST", "captcha"), ("POST", "search"), ("POST", "close")},
    "rera-cmda": {("GET", "status"), ("POST", "search"), ("POST", "export")},
}
SID_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")
FILE_RE = re.compile(r"^[\w.()\-]{1,200}\.pdf$")
TNGIS_FILE_RE = re.compile(r"^[A-Za-z0-9_][\w.\-]{0,79}$")
NETWORK_ERRORS = (OSError, ValueError, http.client.HTTPException)
TIMEOUT_S = int(os.environ.get("FETCHER_TIMEOUT", "210"))  # 3x60s portal load/retries + form fill
STATUS_TIMEOUT_S = 4


UNAVAILABLE = "This service isn't available right now. Try again in a minute."


def status() -> dict:
    """{"reachable": bool} for /api/docs/status. The fetcher's address and errors stay in the server log."""
    try:
        with urllib.request.urlopen(f"{FETCHER_URL}{PREFIX['patta']}/hierarchy", timeout=STATUS_TIMEOUT_S) as r:
            return {"reachable": r.status == 200}
    except NETWORK_ERRORS as e:
        print(f"[docs] fetcher {FETCHER_URL} not reachable: {getattr(e, 'reason', e)}", file=sys.stderr)
        return {"reachable": False}


def rejection(method: str, kind: str, rest: str) -> tuple[int, str] | None:
    """(status, detail) when the request must not be forwarded, else None."""
    head, _, tail = rest.partition("/")
    if head == "loans" and tail:
        if kind != "ec" or method != "GET" or not SID_RE.match(tail):
            return 400, "Invalid search id."
    elif head == "download" and tail:
        if method != "GET" or not SID_RE.match(tail):
            return 400, "Invalid download id."
    elif head == "file" and tail:
        if kind != "tngis" or method != "GET" or ".." in tail or not TNGIS_FILE_RE.fullmatch(tail):
            return 400, "Invalid file name."
    elif head == "results" and tail:
        if kind != "fmb" or method != "GET" or ".." in tail or not FILE_RE.match(tail):
            return 400, "Invalid file name."
    elif (method, rest) not in ALLOWED[kind]:
        return 404, f"Unknown document endpoint: {method} {kind}/{rest}."
    return None


def _proxied_links(obj, kind: str):
    """Point the fetcher's download links back through this server."""
    if not isinstance(obj, dict):
        return obj
    if isinstance(obj.get("download_url"), str):
        dl_kind = "ec" if kind == "upload" else kind          # uploaded ECs are served by the EC route
        obj["download_url"] = f"/api/docs/{dl_kind}/download/{obj['download_url'].rstrip('/').split('/')[-1]}"
    if isinstance(obj.get("pdf_url"), str):
        obj["pdf_url"] = f"/api/docs/{kind}/results/{obj['pdf_url'].rstrip('/').split('/')[-1]}"
    return obj


def _fetch(method: str, url: str, body: bytes | None) -> tuple[bytes, str, int, str | None]:
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return r.read(), r.headers.get("Content-Type", ""), r.status, r.headers.get("Content-Disposition")
    except urllib.error.HTTPError as e:
        return e.read(), e.headers.get("Content-Type", ""), e.code, None


def handle(handler, method: str, kind: str, rest: str, query: str, body: bytes | None = None) -> bool:
    """Forward one request and write the reply to handler; False if kind is not a document route."""
    if kind not in PREFIX:
        return False
    rest = rest.strip("/")
    rejected = rejection(method, kind, rest)
    if rejected:
        handler.send_json({"detail": rejected[1]}, rejected[0])
        return True

    url = f"{FETCHER_URL}{PREFIX[kind]}/{rest}" + (f"?{query}" if query else "")
    try:
        data, ctype, code, disp = _fetch(method, url, body)
    except NETWORK_ERRORS as e:
        reason = getattr(e, "reason", e)
        timed_out = isinstance(e, TimeoutError) or isinstance(reason, TimeoutError) or "timed out" in str(reason).lower()
        if timed_out and status().get("reachable"):
            handler.send_json(
                {"detail": "The government portal took too long to respond (request timed out). Click Refresh or try again."},
                504,
            )
            return True
        print(f"[docs] fetcher {FETCHER_URL} not reachable ({reason}); set FETCHER_URL to change", file=sys.stderr)
        handler.send_json({"detail": UNAVAILABLE}, 503)
        return True

    if "json" in ctype:
        try:
            obj = json.loads(data)
        except ValueError:
            obj = None
        else:
            handler.send_json(_proxied_links(obj, kind), code)
            return True
    handler.send_response(code)
    handler.send_header("Content-Type", ctype or "application/octet-stream")
    handler.send_header("Content-Length", str(len(data)))
    if disp:
        handler.send_header("Content-Disposition", disp)
    handler.end_headers()
    handler.wfile.write(data)
    return True
