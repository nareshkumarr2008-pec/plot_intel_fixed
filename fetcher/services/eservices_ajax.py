"""Load eservices.tn.gov.in taluk / village lists DIRECTLY (no browser).

The View Patta page fills its dropdowns with these calls (captured from a normal Chrome):
  land/ajax.html?page=ruralservice&ser=tlk&distcode=03&lang=en&type=rur&call_type=ser
  land/ajax.html?page=ruralservice&ser=vill&distcode=03&talukcode=01&lang=en&type=rur&call_type=ser

So a village list costs 3 small requests (home page -> form page for the session cookie -> ajax)
instead of a whole browser loading ~30 files. Faster, and far less likely to hit the portal's
rate limit (HTTP 429). The reply format is parsed leniently (HTML <option>s, XML or JSON); if it is
something else the error includes the start of the raw reply.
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

from core.config import ESERVICES_IGNORE_TLS
from core.errors import FetchError

BASE = "https://eservices.tn.gov.in/eservicesnew/"
HOME = BASE + "index.html"
FORM_LINK_RE = re.compile(r'href=["\'](land/chittaCheckNewRural_en\.html\?[^"\']+)["\']', re.I)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
RATE_LIMIT_MSG = ("eservices.tn.gov.in is refusing requests from this internet connection right now "
                  "(HTTP 429 – too many requests). Wait 30–60 minutes and try again.")
CODE_RE = re.compile(r"^[0-9A-Za-z/_\-]{1,12}$")


def _opener():
    ctx = ssl.create_default_context()
    if ESERVICES_IGNORE_TLS:                     # portal certificate has been expired
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                       urllib.request.HTTPSHandler(context=ctx))


def _get(opener, url, referer=None, ajax=False, timeout=30):
    headers = {"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"}
    if referer:
        headers["Referer"] = referer
    if ajax:
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Accept"] = "*/*"
    req = urllib.request.Request(url, headers=headers)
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


def open_session():
    """Home page -> View Patta form page, so the ajax calls carry the same cookies/referer as a browser."""
    opener = _opener()
    home, _ = _get(opener, HOME)
    m = FORM_LINK_RE.search(home)
    if not m:
        raise FetchError("Couldn't find the 'View Patta / Chitta / FMB' link on eservices.tn.gov.in "
                         "(home page changed or not fully loaded).", 502)
    form_url = urllib.parse.urljoin(HOME, unescape(m.group(1)))
    _get(opener, form_url, referer=HOME)
    return opener, form_url


# ------------------------------------------------------------------ reply parsing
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


def parse_options(text):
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
    # last resort: "01~Name#02~Name" / "01|Name;02|Name" style
    pairs = re.findall(r"([0-9A-Za-z/]{1,10})\s*[~|:=]\s*([^#;|~\n]+)", t)
    return _keep(pairs) if len(pairs) >= 2 else []


def _ajax_raw(opener, form_url, **params):
    # same parameter order as the page sends them
    q = {"page": "ruralservice", **params, "lang": "en", "type": "rur", "call_type": "ser"}
    url = BASE + "land/ajax.html?" + urllib.parse.urlencode(q)
    return _get(opener, url, referer=form_url, ajax=True)


def _ajax(opener, form_url, **params):
    text, ctype = _ajax_raw(opener, form_url, **params)
    items = parse_options(text)
    if not items:
        snippet = " ".join(text.split())[:300]
        raise FetchError(f"Unexpected reply from eservices ({ctype or 'no content-type'}): {snippet!r}", 502)
    return items


def get_taluks(district_value, session=None):
    opener, form_url = session or open_session()
    return _ajax(opener, form_url, ser="tlk", distcode=district_value)


def get_villages(district_value, taluk_value, session=None):
    """taluk_value like '01/Y' (hierarchy file) -> talukcode=01 (what the page sends).

    Follows the page's own order: picking a district asks for its taluks first, then picking a
    taluk asks for villages. Asking for villages straight away was answered with just 'false'
    (confirmed live), so the server evidently expects the taluk call first in the same session."""
    opener, form_url = session or open_session()
    _ajax_raw(opener, form_url, ser="tlk", distcode=district_value)          # as when a district is chosen
    return _ajax(opener, form_url, ser="vill", distcode=district_value, talukcode=taluk_value.split("/")[0])
