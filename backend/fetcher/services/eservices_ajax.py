"""Taluk, village and sub-division lists from eservices.tn.gov.in without a browser.

The View Patta (rural) page fills its dropdowns with POSTs whose parameters are in the URL and whose
body is empty (common.js, checked in Nov 2026):
  land/ajax.html?page=ruralservice&ser=dist&lang=en&type=rur&call_type=ser
  land/ajax.html?page=ruralservice&ser=tlk&distcode=22&lang=en&type=rur&call_type=ser
  land/ajax.html?page=ruralservice&ser=vill&distcode=22&talukcode=14&lang=en&type=rur&call_type=ser
  land/ajax.html?page=getSubdivNo&districtCode=22&talukCode=14/Y&villageCode=036&surveyno=369&landtype=R&flag=F
      -> <root><subdiv><subdivcode>1</subdivcode></subdiv>...<flag>true</flag></root>
A few small requests are far less likely than a full browser to trip the portal's HTTP 429 limit.
"""
import http.cookiejar
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape

import uuid
import time

from core.config import BROWSER_UA as UA, ESERVICES_IGNORE_TLS
from core.errors import FetchError
from services.eservices_shared.constants import ESERVICES_URL, RATE_LIMIT_MSG

HOME = ESERVICES_URL
BASE = "https://eservices.tn.gov.in/"
TOKEN_SECRET = "8fJrV9xB2sLz3NeYqWTmDk6AgChPXUoQ"
FORM_LINK_RE = re.compile(r'href=["\'](land/chittaCheckNewRural_en\.html\?[^"\']+)["\']', re.I)
CODE_RE = re.compile(r"^[0-9A-Za-z/_\-]{1,12}$")


def _opener():
    ctx = ssl.create_default_context()
    if ESERVICES_IGNORE_TLS:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                     urllib.request.HTTPSHandler(context=ctx))
    op._cookie_jar = jar
    return op


def _get(opener, url, referer=None, ajax=False, timeout=30, data=None, headers_extra=None):
    headers = {"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"}
    if referer:
        headers["Referer"] = referer
    if ajax:
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Accept"] = "*/*"
    if headers_extra:
        headers.update(headers_extra)
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with opener.open(req, timeout=timeout) as r:
            charset = r.headers.get_content_charset() or "utf-8"
            return r.read().decode(charset, errors="replace"), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise FetchError(RATE_LIMIT_MSG, 503)
        raise FetchError(f"eservices.tn.gov.in returned HTTP {e.code} for {url.split('?')[0]}", 502)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(f"Could not reach eservices.tn.gov.in: {getattr(e, 'reason', e)}", 502)


def open_session() -> tuple:
    """Open CitizenServices -> menu 1 -> ViewChitta auth token on eservices.tn.gov.in."""
    opener = _opener()
    _get(opener, BASE)
    _get(opener, BASE + "api/menu/open?id=1", referer=BASE)
    tok_raw, _ = _get(opener, BASE + "api/auth/token", referer=BASE + "login/ViewChitta.html",
                      headers_extra={"secretKey": TOKEN_SECRET})
    try:
        tok = json.loads(tok_raw).get("token", "")
    except ValueError:
        tok = ""
    if not tok:
        raise FetchError("Could not obtain session token from eservices.tn.gov.in.", 502)
    return opener, tok


def _clean(s):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def _keep(pairs):
    out, seen = [], set()
    for v, t in pairs:
        v, t = (v or "").strip(), _clean(t)
        if not v or not t or "select" in t.lower() or v in seen:
            continue
        seen.add(v)
        out.append({"value": v, "label": t})
    return out


def _from_json(obj):
    pairs = []
    items = obj if isinstance(obj, list) else next((x for x in obj.values() if isinstance(x, list)), []) \
        if isinstance(obj, dict) else []
    for it in items:
        if isinstance(it, dict):
            vals = [str(x) for x in it.values() if x is not None]
            code = next((x for x in vals if CODE_RE.match(x)), None)
            name = max((x for x in vals if x != code), key=len, default=None)
            if code and name:
                pairs.append((code, name))
        elif isinstance(it, (list, tuple)) and len(it) >= 2:
            pairs.append((str(it[0]), str(it[1])))
    if isinstance(obj, dict) and not pairs:
        pairs = [(k, v) for k, v in obj.items() if isinstance(v, str) and CODE_RE.match(k)]
    return pairs


def _from_xml(root):
    pairs = []
    for el in root.iter():
        kids = [c for c in el if len(c) == 0]
        if el.attrib and not kids:                                  # <taluk code="01" name="X"/>
            vals = list(el.attrib.values())
            code = next((x for x in vals if CODE_RE.match(x)), None)
            name = max((x for x in vals if x != code), key=len, default=None)
            if code and name:
                pairs.append((code, name))
        elif len(kids) >= 2 and len(kids) == len(el):               # <row><code>01</code><name>X</name></row>
            texts = [(c.text or "").strip() for c in kids]
            code = next((x for x in texts if CODE_RE.match(x)), None)
            name = max((x for x in texts if x != code), key=len, default=None)
            if code and name:
                pairs.append((code, name))
    return pairs


def parse_options(text: str) -> list[dict]:
    t = (text or "").strip()
    if not t:
        return []
    if t[0] in "[{":
        try:
            return _keep(_from_json(json.loads(t)))
        except ValueError:
            pass
    if "<option" in t.lower():
        return _keep(re.findall(r"<option[^>]*?value\s*=\s*[\"']?([^\"'\s>]*)[\"']?[^>]*>(.*?)</option>", t, re.I | re.S))
    if t.startswith("<"):
        try:
            return _keep(_from_xml(ET.fromstring(t)))
        except ET.ParseError:
            pass
    # "01~Name#02~Name" or "01|Name;02|Name"
    pairs = re.findall(r"([0-9A-Za-z/]{1,10})\s*[~|:=]\s*([^#;|~\n]+)", t)
    return _keep(pairs) if len(pairs) >= 2 else []


def parse_subdivisions(text: str) -> tuple[bool, list[str]]:
    """getSubdivNo reply -> (known, codes). known is False when eservices answers <flag>false</flag>
    (the page then alerts 'Invalid Survey No')."""
    try:
        root = ET.fromstring((text or "").strip())
    except ET.ParseError:
        raise _unexpected(text, "")
    known = (root.findtext("flag") or "").strip().lower() != "false"
    codes = (el.text.strip() for el in root.iter("subdivcode") if el.text and el.text.strip())
    return known, list(dict.fromkeys(codes))


def _unexpected(text, ctype):
    snippet = " ".join((text or "").split())[:300]
    return FetchError(f"Unexpected reply from eservices.tn.gov.in ({ctype or 'no content-type'}): {snippet!r}", 502)


def _post(opener, form_url, query):
    url = BASE + "land/ajax.html?" + urllib.parse.urlencode(query)
    return _get(opener, url, referer=form_url, ajax=True, data=b"")


def _ajax_raw(opener, form_url, **params):
    # The portal expects the parameters in the page's own order.
    return _post(opener, form_url, {"page": "ruralservice", **params, "lang": "en", "type": "rur", "call_type": "ser"})


def _options_or_raise(text, ctype):
    items = parse_options(text)
    if not items:
        raise _unexpected(text, ctype)
    return items


def _ajax(opener, form_url, **params):
    return _options_or_raise(*_ajax_raw(opener, form_url, **params))


def _choose_district(opener, form_url, district_value):
    """Replay the page: the district list loads first, then choosing a district loads its taluks.
    The portal answers 'false' to a taluk or village call that skips a step (seen live)."""
    _ajax_raw(opener, form_url, ser="dist")
    return _ajax_raw(opener, form_url, ser="tlk", distcode=district_value)


def _same_code(a, b):
    return str(a).split("/")[0].strip().lstrip("0") == str(b).split("/")[0].strip().lstrip("0")


def _taluk_value(taluks_text, taluk_code):
    """The page's taluk value is 'tcode/nflag' (e.g. '14/Y'); getSubdivNo needs it whole."""
    try:
        taluks = json.loads(taluks_text)
    except ValueError:
        raise _unexpected(taluks_text, "")
    for t in taluks if isinstance(taluks, list) else []:
        if isinstance(t, dict) and _same_code(t.get("tcode", ""), taluk_code):
            return f"{str(t['tcode']).strip()}/{str(t.get('nflag') or 'N').strip()}"
    raise FetchError(f"Taluk code {taluk_code} is not in the eservices.tn.gov.in taluk list.", 404)


def _village_value(villages, village_code):
    hit = next((v["value"] for v in villages if _same_code(v["value"], village_code)), None)
    if hit is None:
        raise FetchError(f"Village code {village_code} is not in the eservices.tn.gov.in village list.", 404)
    return hit


def _post_api(opener, tok: str, fields: dict):
    """Refresh CSRF token and POST multipart form data to /api/data on the new ViewChitta API."""
    csrf_raw, _ = _get(opener, BASE + "csrf", referer=BASE + "login/ViewChitta.html")
    jar = getattr(opener, "_cookie_jar", None)
    xsrf = next((c.value for c in jar if c.name == "XSRF-TOKEN" and c.value), "") if jar else ""
    if not xsrf:
        try:
            xsrf = json.loads(csrf_raw).get("token", "")
        except ValueError:
            xsrf = ""
    ts = str(int(time.time() * 1000))
    nonce = f"{ts}-{uuid.uuid4().hex[:10]}"
    boundary = uuid.uuid4().hex
    all_fields = {"lang": "en", "timestamp": ts, "nonce": nonce, "form_type": "Chitta", **fields}
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
             for k, v in all_fields.items()]
    parts.append(f"--{boundary}--\r\n".encode())
    raw, ctype = _get(
        opener,
        BASE + "api/data",
        referer=BASE + "login/ViewChitta.html",
        data=b"".join(parts),
        headers_extra={
            "Authorization": "Bearer " + tok,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "X-XSRF-TOKEN": xsrf,
            "timestamp": ts,
            "nonce": nonce,
        },
    )
    try:
        return json.loads(raw)
    except ValueError:
        raise _unexpected(raw, ctype)


def get_taluks(district_value: str, session: tuple | None = None) -> list[dict]:
    opener, tok = session or open_session()
    if isinstance(tok, str) and tok and not tok.startswith("http"):
        resp = _post_api(opener, tok, {"dist": district_value})
        items = resp.get("data") or []
        return [{"value": f"{str(t['tcode']).strip()}/{str(t.get('nflag') or 'N').strip()}",
                 "label": _clean(t.get("tname"))}
                for t in items if isinstance(t, dict) and t.get("tcode")]
    return _options_or_raise(*_choose_district(opener, tok, district_value))


def get_villages(district_value: str, taluk_value: str, session: tuple | None = None) -> list[dict]:
    """taluk_value like '01/Y' (hierarchy file) -> talukcode=01 (what the page sends)."""
    opener, tok = session or open_session()
    if isinstance(tok, str) and tok and not tok.startswith("http"):
        resp = _post_api(opener, tok, {"dist": district_value, "tlk": taluk_value.split("/")[0]})
        items = resp.get("data") or []
        out = [{"value": str(v["villagecode"]).strip(), "label": _clean(v.get("villagename"))}
               for v in items if isinstance(v, dict) and v.get("villagecode")]
        if not out:
            raise _unexpected(json.dumps(resp), "application/json")
        return out
    _choose_district(opener, tok, district_value)
    return _ajax(opener, tok, ser="vill", distcode=district_value, talukcode=taluk_value.split("/")[0])


def list_subdivisions(district_value: str, taluk_code: str, village_code: str, survey_no: str,
                      session: tuple | None = None) -> tuple[bool, list[str]]:
    """Sub-divisions eservices lists today for a rural survey number. Returns (known, codes)."""
    opener, tok = session or open_session()
    if isinstance(tok, str) and tok and not tok.startswith("http"):
        taluks_resp = _post_api(opener, tok, {"dist": district_value})
        taluk = _taluk_value(json.dumps(taluks_resp.get("data") or []), taluk_code)
        tcode = taluk.split("/")[0]
        vills = get_villages(district_value, tcode, session=(opener, tok))
        vcode = _village_value(vills, village_code)
        resp = _post_api(opener, tok, {
            "area_flag": "", "dist": district_value, "tlk": tcode,
            "vill": vcode, "sur": survey_no, "ltype": "R" if taluk.endswith("/Y") else "R",
        })
        sub_obj = (resp.get("data") or {}).get("subdiv")
        if sub_obj is None:
            return False, []
        if not isinstance(sub_obj, list):
            return False, []
        codes = [str(s.get("SubdivNo") or "").strip() for s in sub_obj if isinstance(s, dict) and str(s.get("SubdivNo") or "").strip()]
        return bool(codes), list(dict.fromkeys(codes))
    taluks_text, _ = _choose_district(opener, tok, district_value)
    taluk = _taluk_value(taluks_text, taluk_code)
    villages = _ajax(opener, tok, ser="vill", distcode=district_value, talukcode=taluk.split("/")[0])
    text, _ = _post(opener, tok, {
        "page": "getSubdivNo", "districtCode": district_value, "talukCode": taluk,
        "villageCode": _village_value(villages, village_code), "surveyno": survey_no,
        # the Rural/Natham choice only exists for nflag=Y taluks; otherwise the page sends it empty
        "landtype": "R" if taluk.endswith("/Y") else "", "flag": "F"})
    return parse_subdivisions(text)
