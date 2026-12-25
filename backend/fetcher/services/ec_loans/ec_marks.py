"""ec_marks: survey numbers and the extent named in an EC entry, and Section 47-A remarks in the EC text.

Both read only what is written next to a clear label, so an EC laid out in another way gives nothing (the report
then says "not checked") rather than a wrong flag."""
import re

from services.tamil import fix_order, has_tamil, to_english_name

from .patterns import DOC_RE

# "Survey No./ : 148/1, 148/2", "S.No. 148", "புல எண் / உட்பிரிவு : 148/1"
_SURVEY_LABEL = r"(?:survey\s*(?:no|number)s?\.?|\bs\.\s*no\.?|புல\s*எண்(?:\s*/\s*உட்பிரிவு)?)"
_ONE = r"\d{1,4}[A-Za-z]?(?:\s*/\s*[0-9A-Za-z]{1,4})*"
SURVEY_RE = re.compile(_SURVEY_LABEL + r"[\s./:\-]*(" + _ONE + r"(?:\s*(?:,|&|\band\b)\s*" + _ONE + r")*)", re.I)
_ITEM_RE = re.compile(_ONE)
_YEAR_PART = re.compile(r"/\s*(?:19|20)\d{2}$")

# "Section 47-A", "u/s 47A", "Sec. 47 (A)", "47-A of the Indian Stamp Act", "பிரிவு 47(அ)"
S47A_RE = re.compile(
    r"(?:(?:sec(?:tion)?\.?|u\s*/\s*s\.?|பிரிவு)\s*47\s*[-(]?\s*(?:a|அ|ஏ)\b\)?"
    r"|(?<![\d/])47\s*-?\s*\(?a\)?\s+(?:of\s+)?(?:the\s+)?(?:indian\s+)?stamp)",
    re.I,
)


# "Extent: 0.24.00 Hect", "Extent : 2400 Sq.Ft.", "பரப்பு: 50 சென்ட்": a number with its unit after an extent label
_UNIT = (r"(?:sq\.?\s*(?:ft|feet)|square\s*(?:feet|met(?:re|er)s?)|sq\.?\s*m(?:t|ts|etres?|eters?)?\b|cents?|acres?"
         r"|hect(?:ares?)?|ares?\b|சதுர\s*அடி|சென்ட்|ஏக்கர்|ஹெக்டேர்)")
EXTENT_RE = re.compile(r"(?:extent|பரப்பு|பரப்பளவு)\s*[:\-.]?\s*((?:\d{1,3}\s*[-.]\s*\d{1,2}\s*[.]\s*\d{1,2}|\d[\d,]*(?:\.\d+)?)"
                       r"\s*" + _UNIT + r")", re.I)


def extent_in(block: str) -> str:
    """The extent written after an extent label in one EC entry, with its unit ("0.24.00 Hect", "2400 Sq.Ft"), or ""."""
    m = EXTENT_RE.search(block)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


# "Name of Executant(s) : 1. RAMU 2. SITA Name of Claimant(s) : KUMAR"
# Tamil: "எழுதிக்கொடுத்தவர் பெயர்(கள்) : ... எழுதிவாங்கியவர் பெயர்(கள்) : ..."
_EXEC_LABEL = (r"(?:name\s+of\s+)?executants?(?:\s*\(\s*s\s*\))?"
               r"|எழுதி\s*க்கொடுத்தவர்(?:\s*பெயர்)?(?:\s*\(\s*கள்\s*\))?"
               r"|எழுதி\s*கொடுத்தவர்(?:\s*பெயர்)?(?:\s*\(\s*கள்\s*\))?"
               r"|எழுதுபவர்(?:\s*\(\s*கள்\s*\))?")
_CLAIM_LABEL = (r"(?:name\s+of\s+)?claimants?(?:\s*\(\s*s\s*\))?"
                r"|எழுதி\s*வாங்கியவர்(?:\s*பெயர்)?(?:\s*\(\s*கள்\s*\))?"
                r"|எழுதிவாங்கியவர்(?:\s*பெயர்)?(?:\s*\(\s*கள்\s*\))?"
                r"|வாங்குபவர்(?:\s*\(\s*கள்\s*\))?")
_PARTY_STOP = (
    r"(?:(?:name\s+of\s+)?(?:executants?|claimants?)(?:\s*\(\s*s\s*\))?"
    r"|எழுதி\s*க்கொடுத்தவர்|எழுதி\s*கொடுத்தவர்|எழுதி\s*வாங்கியவர்|எழுதுபவர்|வாங்குபவர்"
    r"|vol(?:ume)?\.?\s*no\.?|page\s*no\.?|cd\s*(?:no|number)\.?|pr\s*(?:no|number)\.?"
    r"|consideration(?:\s+value)?|market\s+value|prev(?:ious)?\.?\s*doc(?:ument)?"
    r"|document\s+remarks?|schedule\s+remarks?|property\s+(?:type|extent|details)"
    r"|survey\s*(?:no|number)s?\.?|\bs\.\s*no\.?|boundaries|village\s*name|\bvillage\b"
    r"|plot\s*no\.?|door\s*no\.?|flat\s*no\.?|extent\b|date\s+of|nature\s+of"
    r"|தொகுதி|பக்க\s*எண்|கைமாற்றுத்\s*தொகை|சந்தை\s*மதிப்பு|முந்தைய\s*ஆவண"
    r"|ஆவணக்\s*குறிப்பு|சொத்து\s*விவரம்|புல\s*எண்|பரப்பு|பரப்பளவு|நான்கு\s*எல்லை"
    r"|மனை\s*எண்|ஆவண\s*எண்|பதிவு\s*நாள்|$)"
)
_EXEC_RE = re.compile(r"(?:" + _EXEC_LABEL + r")\s*[:\-–—.]*\s*(.{1,300}?)(?=\s*(?:" + _PARTY_STOP + r"))", re.I)
_CLAIM_RE = re.compile(r"(?:" + _CLAIM_LABEL + r")\s*[:\-–—.]*\s*(.{1,300}?)(?=\s*(?:" + _PARTY_STOP + r"))", re.I)
_NO_NAME_RE = re.compile(r"^(?:[-–—./,\s]|nil|n/a|na|none|\(\s*s\s*\)|\(\s*கள்\s*\))*$", re.I)


def _clean_party(raw: str) -> str:
    text = re.sub(r"\s+", " ", raw or "").strip(" :;-–—.,")
    if not text or _NO_NAME_RE.match(text):
        return ""
    # Turn numbered lists like "1. RAMU 2. KUMAR" or "1. RAMU, 2. KUMAR" into "RAMU, KUMAR".
    parts = [p.strip(" ,;:-–—.") for p in re.split(r"(?:^|\s+|,\s*)\d{1,2}\s*[.)]\s+", text) if p.strip(" ,;:-–—.")]
    if len(parts) >= 2:
        text = ", ".join(dict.fromkeys(parts))
    elif parts:
        text = parts[0]
    text = text.strip(" :;-–—.,")
    if not text or _NO_NAME_RE.match(text):
        return ""
    return text[:240]


def _extract_party(pattern: re.Pattern, block: str) -> str:
    names = []
    for m in pattern.finditer(block):
        cleaned = _clean_party(m.group(1))
        if cleaned and cleaned not in names:
            names.append(cleaned)
    return ", ".join(names)[:240]


_TNREGINET_PARTY_STOP = re.compile(
    r"(?:consideration\s+value|market\s+value|pr\s+number|document\s+remarks?"
    r"|schedule\s+\d+\s+details|கைமாற்றுத்\s*தொகை|சந்தை\s*மதிப்பு|முந்தைய\s*ஆவண)",
    re.I,
)
_VOL_PAGE_TAIL = re.compile(
    r"(?:\s+\d{1,6}\s*,\s*\d{1,6}(?:\s+\d{1,3})?(?:\s+\d{1,2}[-/.](?:\d{1,2}|[A-Za-z]{3})[-/.](?:19|20)\d{2})*"
    r"|\s+[-–—/]+\s*\d{1,3}(?:\s+\d{1,3}|\s+\d{1,2}[-/.](?:\d{1,2}|[A-Za-z]{3})[-/.](?:19|20)\d{2})*"
    r"|\s+[-–—/]+)+\s*$",
    re.I,
)
_LIST_START_RE = re.compile(r"(?:^|\s)1\s*\.\s+")


def _strip_vol_tail(raw: str) -> str:
    return _VOL_PAGE_TAIL.sub("", (raw or "").strip()).strip(" :;-–—.,")


def _parties_from_tnreginet_row(block: str) -> tuple[str, str]:
    """Read executant & claimant from TNREGINET's two consecutive '1. ...' lists before Consideration/Market/PR."""
    cut = _TNREGINET_PARTY_STOP.search(block)
    if not cut:
        return "", ""
    head = block[:cut.start()]
    starts = list(_LIST_START_RE.finditer(head))
    if not starts:
        return "", ""
    first_start = starts[0].start()
    if len(starts) >= 2:
        exec_raw = head[first_start:starts[1].start()]
        claim_raw = _strip_vol_tail(head[starts[1].start():])
        return _clean_party(exec_raw), _clean_party(claim_raw)
    return _clean_party(_strip_vol_tail(head[first_start:])), ""


def parties_in(block: str) -> tuple[str, str]:
    """(executant, claimant) names read from clear labels or TNREGINET's '1. ... 1. ...' row layout."""
    exec_name = _extract_party(_EXEC_RE, block)
    claim_name = _extract_party(_CLAIM_RE, block)
    if exec_name or claim_name:
        return exec_name, claim_name
    return _parties_from_tnreginet_row(block)


_TAMIL_TERM_MAP = (
    # Major Indian banks (order: full phrases before single words)
    (r"பாரத\s*ஸ்டேட்\s*(?:வங்கி|பேங்க்|பேங்)", "State Bank of India"),
    (r"ஸ்டேட்\s*(?:வங்கி|பேங்க்|பேங்)\s*ஆ[ஃப்]{1,2}\s*இந்தியா", "State Bank of India"),
    (r"எச்\s*டி\s*எ\s*ஃ?\s*[பப்]?[்]?\s*சி", "HDFC"),
    (r"ஐ\s*சி\s*ஐ\s*சி\s*ஐ", "ICICI"),
    (r"ஐ\s*டி\s*பி\s*ஐ", "IDBI"),
    (r"ஐ\s*டி\s*எ[ஃப்]{1,2}\s*சி\s*ஃ?பர்ஸ்ட்", "IDFC First"),
    (r"ஆக்\s*[ஸச]\s*ிஸ்", "Axis"),
    (r"கோடக்\s*மஹிந்திரா|கோட்டக்\s*மகிந்திரா", "Kotak Mahindra"),
    (r"பி\s*என்\s*ப[ிீ]\s*ஹவுசிங்", "PNB Housing"),
    (r"பஞ்சாப்\s*நேஷனல்\s*(?:வங்கி|பேங்க்|பேங்)", "Punjab National Bank"),
    (r"பி\s*என்\s*ப[ிீ]", "PNB"),
    (r"எல்\s*ஐ\s*சி\s*ஹவுசிங்", "LIC Housing"),
    (r"எல்\s*ஐ\s*சி", "LIC"),
    (r"ரெப்கோ\s*ஹோம்", "Repco Home"),
    (r"ரெப்கோ", "Repco"),
    (r"சிதாரா\s*ஹவுசிங்", "Sitara Housing"),
    (r"முன்னர்\s*சேவா\s*கிரிஹ்\s*ரின்", "formerly Sewa Grih Rin"),
    (r"இந்தியன்\s*ஓவர்சீஸ்\s*(?:வங்கி|பேங்க்|பேங்)", "Indian Overseas Bank"),
    (r"இந்தியன்\s*(?:வங்கி|பேங்க்|பேங்)", "Indian Bank"),
    (r"கனரா\s*(?:வங்கி|பேங்க்|பேங்)", "Canara Bank"),
    (r"யூனியன்\s*(?:வங்கி|பேங்க்|பேங்)\s*ஆ[ஃப்]{1,2}\s*இந்தியா", "Union Bank of India"),
    (r"(?:பாங்க்|பேங்க்|பேங்|வங்கி)\s*ஆ[ஃப்]{1,2}\s*பரோடா", "Bank of Baroda"),
    (r"(?:பாங்க்|பேங்க்|பேங்|வங்கி)\s*ஆ[ஃப்]{1,2}\s*இந்தியா", "Bank of India"),
    (r"இண்டஸ்\s*இண்ட்", "IndusInd"),
    (r"ஃ?பெடரல்\s*(?:வங்கி|பேங்க்|பேங்)", "Federal Bank"),
    (r"யெஸ்\s*(?:வங்கி|பேங்க்|பேங்)", "Yes Bank"),
    (r"கரூர்\s*வைசியா", "Karur Vysya"),
    (r"சிட்டி\s*யூனியன்", "City Union"),
    (r"சவுத்\s*இந்தியன்", "South Indian"),
    (r"தமிழ்நாடு\s*மெர்க்கன்டைல்", "Tamilnad Mercantile"),
    (r"பந்தன்\s*(?:வங்கி|பேங்க்|பேங்)", "Bandhan Bank"),
    (r"ஆர்\s*பி\s*எல்\s*(?:வங்கி|பேங்க்|பேங்)", "RBL Bank"),
    (r"பஜாஜ்\s*ஹவுசிங்", "Bajaj Housing"),
    (r"பஜாஜ்\s*ஃ?பைனான்ஸ்", "Bajaj Finance"),
    (r"சுந்தரம்\s*ஹோம்", "Sundaram Home"),
    (r"சுந்தரம்\s*ஃ?பைனான்ஸ்", "Sundaram Finance"),
    (r"டாடா\s*கேபிட்டல்", "Tata Capital"),
    (r"முத்தூட்\s*ஃ?பைனான்ஸ்", "Muthoot Finance"),
    (r"மணப்புரம்\s*ஃ?பைனான்ஸ்", "Manappuram Finance"),
    (r"ஸ்ரீராம்\s*ஃ?பைனான்ஸ்", "Shriram Finance"),
    (r"சோழமண்டலம்", "Cholamandalam"),
    (r"ஆதார்\s*ஹவுசிங்", "Aadhar Housing"),
    (r"ஹோம்\s*ஃ?பர்ஸ்ட்", "Home First"),
    (r"ஆப்டஸ்\s*வேல்யூ", "Aptus Value"),
    (r"இந்தியா\s*ஷெல்டர்", "India Shelter"),
    (r"டி\s*சி\s*பி\s*(?:வங்கி|பேங்க்|பேங்)", "DCB Bank"),
    (r"டி\s*பி\s*எஸ்\s*(?:வங்கி|பேங்க்|பேங்)", "DBS Bank"),
    (r"ஹெச்\s*எஸ்\s*பி\s*சி", "HSBC"),
    (r"ஸ்டாண்டர்ட்\s*சார்ட்டர்ட்", "Standard Chartered"),
    # Common institutional, legal & relation terms
    (r"ஹவுசிங்", "Housing"),
    (r"ஹோம்", "Home"),
    (r"வங்கி|பேங்க்|பேங்", "Bank"),
    (r"ஃபைனான்ஸ்|பைனான்ஸ்", "Finance"),
    (r"ப்ராபர்ட்டீஸ்|பிராபர்ட்டீஸ்", "Properties"),
    (r"டெவலப்பர்ஸ்", "Developers"),
    (r"எல்\s*எல்\s*பி", "LLP"),
    (r"லிமிடெட்|லிமிடேட்|\(\s*லிமி\.?\s*\)|லிமி\.?", "Ltd."),
    (r"பிரைவேட்", "Pvt."),
    (r"கார்ப்பரேஷன்", "Corporation"),
    (r"கூட்டுறவு", "Co-op"),
    (r"தொடக்க\s*வேளாண்மை", "Primary Agricultural"),
    (r"முன்னர்", "formerly"),
    (r"மற்றும்", "and"),
    (r"\(\s*முதல்வர்கள்\s*\)|\(\s*முத\.\s*\)", "(Principals)"),
    (r"\(\s*முகவர்கள்\s*\)|\(\s*முக\.\s*\)", "(Agents)"),
    (r"\(\s*முதல்வர்\s*\)", "(Principal)"),
    (r"\(\s*முகவர்\s*\)", "(Agent)"),
    # Common Tamil initials
    (r"ஆர்\.", "R."),
    (r"கே\.", "K."),
    (r"எஸ்\.", "S."),
    (r"எம்\.", "M."),
    (r"என்\.", "N."),
    (r"பி\.", "P."),
    (r"வி\.", "V."),
    (r"டி\.", "D."),
    (r"சி\.", "C."),
    (r"ஜெ\.|ஜே\.", "J."),
    (r"ஏ\.", "A."),
    (r"ஜி\.", "G."),
    (r"எல்\.", "L."),
    (r"வெ\.", "V."),
)


def english_party(raw: str) -> str:
    """Readable English version of an EC executant/claimant/lender name (keeps English text untouched)."""
    text = (raw or "").strip()
    if not text:
        return ""
    if not has_tamil(text):
        return text
    parts = []
    for part in text.split(","):
        p = part.strip()
        if not p:
            continue
        for pat, rep in _TAMIL_TERM_MAP:
            p = re.sub(pat, rep, p)
        eng = to_english_name(p)
        eng = re.sub(r"\s+", " ", eng).strip(" ,")
        if eng:
            parts.append(eng)
    return ", ".join(parts)


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).upper()


def surveys_in(block: str) -> list[str]:
    """Survey numbers written after a survey label in one EC entry ("148/1"), without repeats."""
    out = []
    for m in SURVEY_RE.finditer(block):
        for item in _ITEM_RE.findall(m.group(1)):
            label = _norm(item)
            if not _YEAR_PART.search(label) and label not in out:   # "1234/2015" is a document number
                out.append(label)
    return out


def section_47a(text: str, doc_nos: list[str]) -> list[dict]:
    """Each Section 47-A remark: {doc_no: the entry it sits under ("" if none), text: the words around it}."""
    flat = re.sub(r"\s+", " ", fix_order(text))
    wanted = set(doc_nos)
    starts = []
    for m in DOC_RE.finditer(flat):
        doc = f"{int(m.group(1))}/{m.group(2)}"
        if doc in wanted and doc not in {d for _, d in starts}:
            starts.append((m.start(), doc))
    out = []
    for m in S47A_RE.finditer(flat):
        doc = max((s for s in starts if s[0] <= m.start()), default=(0, ""))[1]
        snippet = flat[max(0, m.start() - 60): m.end() + 60].strip()
        if not any(x["doc_no"] == doc for x in out):
            out.append({"doc_no": doc, "text": snippet})
    return out
