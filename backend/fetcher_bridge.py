"""Bridge from the map server to your document fetcher (EC + Patta/Chitta).

The browser never talks to the fetcher directly. It calls this server at /api/docs/...,
and we forward to the fetcher service (the FastAPI app with routes/ec_routes.py and
routes/view_patta_routes.py):

  /api/docs/ec/<endpoint>      ->  {FETCHER_URL}/api/ec/<endpoint>
  /api/docs/patta/<endpoint>   ->  {FETCHER_URL}/api/view-patta/<endpoint>
  /api/docs/fmb/<endpoint>     ->  {FETCHER_URL}/api/fmb/<endpoint>
  /api/docs/status             ->  is the fetcher reachable?

Set FETCHER_URL (default http://localhost:8001). Only the documented endpoints are
forwarded; anything else is rejected.
"""
import json, os, re, urllib.error, urllib.request

FETCHER_URL = os.environ.get("FETCHER_URL", "http://localhost:8001").rstrip("/")
PREFIX = {"ec": "/api/ec", "patta": "/api/view-patta", "fmb": "/api/fmb", "report": "/api/report", "upload": "/api/upload", "areg": "/api/a-register", "tslr": "/api/tslr", "waqf": "/api/waqf", "tngis": "/api/tngis", "guideline": "/api/guideline"}
ALLOWED = {
    "report": {("POST", "summary")},
    "upload": {("POST", "file")},
    "ec": {("GET", "hierarchy"), ("GET", "villages"), ("GET", "document-sros"), ("GET", "find-village"),
           ("POST", "start-search"), ("POST", "submit-captcha")},
    "fmb": {("GET", "hierarchy"), ("GET", "villages"),
            ("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "patta": {("GET", "hierarchy"), ("GET", "villages"),
              ("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "areg": {("POST", "start-search"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "tslr": {("POST", "start-search"), ("POST", "choose"), ("POST", "send-otp"), ("POST", "submit-otp")},
    "waqf": {("POST", "start"), ("POST", "captcha"), ("POST", "search")},
    "tngis": {("GET", "status"), ("POST", "login"), ("POST", "captcha"), ("POST", "submit-login"),
              ("POST", "lookup"), ("POST", "logout")},
    "guideline": {("POST", "lookup")},
}
SID_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")
FILE_RE = re.compile(r"^[\w.()\-]{1,200}\.pdf$")          # fmb results/<filename>.pdf
TIMEOUT_S = int(os.environ.get("FETCHER_TIMEOUT", "150"))  # portals are slow; a search can take a minute


def status():
    try:
        with urllib.request.urlopen(f"{FETCHER_URL}{PREFIX['patta']}/hierarchy", timeout=4) as r:
            return {"fetcher_url": FETCHER_URL, "reachable": r.status == 200}
    except Exception as e:  # noqa: BLE001
        return {"fetcher_url": FETCHER_URL, "reachable": False, "error": str(getattr(e, "reason", e))}


def handle(handler, method, kind, rest, query, body=None):
    """Forward one request. Returns True if handled."""
    if kind not in PREFIX:
        return False
    rest = rest.strip("/")
    if rest.startswith("loans/"):
        sid = rest.split("/", 1)[1]
        if kind != "ec" or method != "GET" or not SID_RE.match(sid):
            handler.send_json({"detail": "bad id"}, 400)
            return True
    elif rest.startswith("download/"):
        sid = rest.split("/", 1)[1]
        if method != "GET" or not SID_RE.match(sid):
            handler.send_json({"detail": "bad download id"}, 400)
            return True
    elif rest.startswith("file/"):
        name = rest.split("/", 1)[1]
        if kind != "tngis" or method != "GET" or not re.fullmatch(r"[\w.\-]{1,80}", name):
            handler.send_json({"detail": "bad file name"}, 400)
            return True
    elif rest.startswith("results/"):
        name = rest.split("/", 1)[1]
        if kind != "fmb" or method != "GET" or ".." in name or not FILE_RE.match(name):
            handler.send_json({"detail": "bad file name"}, 400)
            return True
    elif (method, rest) not in ALLOWED[kind]:
        handler.send_json({"detail": f"not allowed: {method} {kind}/{rest}"}, 404)
        return True

    url = f"{FETCHER_URL}{PREFIX[kind]}/{rest}" + (f"?{query}" if query else "")
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            data, ctype, code, disp = r.read(), r.headers.get("Content-Type", ""), r.status, r.headers.get("Content-Disposition")
    except urllib.error.HTTPError as e:
        data, ctype, code, disp = e.read(), e.headers.get("Content-Type", ""), e.code, None
    except Exception as e:  # noqa: BLE001  (connection refused, timeout…)
        handler.send_json({"detail": f"Document fetcher not reachable at {FETCHER_URL}: "
                                     f"{getattr(e, 'reason', e)}. Start it or set FETCHER_URL."}, 503)
        return True

    if "json" in ctype:
        try:
            obj = json.loads(data)
            # rewrite the fetcher's download link so the browser comes back through us
            if isinstance(obj, dict) and isinstance(obj.get("download_url"), str):
                dl_kind = "ec" if kind == "upload" else kind          # uploaded ECs are served by the EC route
                obj["download_url"] = f"/api/docs/{dl_kind}/download/{obj['download_url'].rstrip('/').split('/')[-1]}"
            if isinstance(obj, dict) and isinstance(obj.get("pdf_url"), str):            # fmb
                obj["pdf_url"] = f"/api/docs/{kind}/results/{obj['pdf_url'].rstrip('/').split('/')[-1]}"
            handler.send_json(obj, code)
            return True
        except ValueError:
            pass
    handler.send_response(code)
    handler.send_header("Content-Type", ctype or "application/octet-stream")
    handler.send_header("Content-Length", str(len(data)))
    if disp:
        handler.send_header("Content-Disposition", disp)
    handler.end_headers()
    handler.wfile.write(data)
    return True