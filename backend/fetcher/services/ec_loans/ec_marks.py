"""ec_marks: survey numbers and the extent named in an EC entry, and Section 47-A remarks in the EC text.

Both read only what is written next to a clear label, so an EC laid out in another way gives nothing (the report
then says "not checked") rather than a wrong flag."""
import re

from services.tamil import fix_order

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
