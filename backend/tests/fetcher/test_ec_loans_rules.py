import sys

import _targets
import pytest
from fixtures.ec_pdf import EC_LINES, make_pdf

loans = _targets.load("ec_loans")


def test_classify():
    assert loans.classify("Mortgage Receipt") == "loan closed"
    assert loans.classify("Simple Mortgage") == "loan"
    assert loans.classify("Deposit of Title Deeds") == "loan"
    assert loans.classify("Sale Deed") == "sale"
    assert loans.classify("Gift Settlement") == "gift"
    assert loans.classify("Release") == "loan closed"
    assert loans.classify("unknown thing") == "other"


@pytest.fixture
def ec_pdf(tmp_path):
    path = tmp_path / "ec.pdf"
    path.write_bytes(make_pdf(EC_LINES))
    return str(path)


def test_pdf_text_reads_synthetic_ec(ec_pdf):
    text = loans.pdf_text(ec_pdf)
    assert "1234/2015" in text and "Simple Mortgage" in text


def test_read_with_rules_entries(ec_pdf):
    entries = loans.read_with_rules(loans.pdf_text(ec_pdf))
    by_doc = {e["doc_no"]: e for e in entries}
    assert list(by_doc) == ["1234/2015", "2345/2016", "3456/2018", "4567/2019"]
    assert by_doc["1234/2015"]["nature"] == "sale deed"
    assert by_doc["1234/2015"]["amount"] == "500000"
    assert by_doc["1234/2015"]["date"] == "12-03-2015"
    assert by_doc["2345/2016"]["nature"] == "simple mortgage"
    assert by_doc["3456/2018"]["nature"] == "mortgage receipt"
    assert by_doc["3456/2018"]["refers_to"] == ["2345/2016"]
    assert by_doc["4567/2019"]["nature"] == "mortgage"


def test_find_loans_one_closed_one_open(ec_pdf):
    out = loans.find_loans(loans.read_with_rules(loans.pdf_text(ec_pdf)))
    assert out["open_loans"] == 1
    status = {l["doc_no"]: (l["status"], l["closed_by"]) for l in out["loans"]}
    assert status == {"2345/2016": ("closed", ["3456/2018"]), "4567/2019": ("open", [])}
    assert out["unmatched_closers"] == []
    assert out["verdict"] == "1 loan(s) with no release in this EC."
    kinds = {e["doc_no"]: e["kind"] for e in out["entries"]}
    assert kinds == {"1234/2015": "sale", "2345/2016": "loan", "3456/2018": "loan closed", "4567/2019": "loan"}


def test_analyse_end_to_end_uses_rules(ec_pdf, monkeypatch):
    monkeypatch.delenv("EC_USE_AI", raising=False)
    out = loans.analyse(ec_pdf)
    assert out["method"] == "rules" and out["note"] == ""
    assert out["open_loans"] == 1 and len(out["loans"]) == 2
    assert out["text_chars"] > 50
    assert set(out) == {"verdict", "open_loans", "loans", "unmatched_closers", "entries", "method", "note", "text_chars",
                        "stamp_47a"}


def _never_post(*args, **kwargs):
    raise AssertionError("a test called a real AI provider")


@pytest.fixture
def ai_on(monkeypatch):
    monkeypatch.setenv("EC_USE_AI", "true")
    for name in loans.PROVIDER_KEYS.values():
        monkeypatch.delenv(name, raising=False)
    for module in ("post", "claude_generate", "gemini_generate", "groq_generate"):
        monkeypatch.setattr(sys.modules[f"services.ec_loans.{module}"], "_post", _never_post)


def test_analyse_ai_on_without_keys_falls_back(ec_pdf, ai_on):
    out = loans.analyse(ec_pdf)
    assert out["method"] == "rules"
    assert out["note"] == "EC_USE_AI is on but no AI key is set (ANTHROPIC_API_KEY / GEMINI_API_KEY / GROQ_API_KEY); used rules."


def test_analyse_falls_back_to_rules_when_the_ai_reply_is_not_json(ec_pdf, ai_on, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("AI_ORDER", "claude")
    monkeypatch.setitem(sys.modules["services.ec_loans.analyse"].READERS, "claude",
                        lambda text, key: (loans._json_from('{"entries": [oops]}'), "test-model"))
    out = loans.analyse(ec_pdf)
    assert out["method"] == "rules" and out["open_loans"] == 1
    assert out["note"].startswith("AI unavailable (Claude: The AI reply was not valid JSON.)")


def test_unmatched_closer_is_not_hidden_by_a_longer_document_number():
    out = loans.find_loans([{"doc_no": "5/2001", "nature": "mortgage", "refers_to": []},
                            {"doc_no": "11/2010", "nature": "release", "refers_to": ["5/2001"]},
                            {"doc_no": "1/2010", "nature": "receipt", "refers_to": ["99/1999"]}])
    assert out["unmatched_closers"] == ["1/2010"]


def test_date_matching_handles_undated_documents():
    out = loans.find_loans([{"doc_no": "5/2001", "nature": "mortgage", "refers_to": []},
                            {"doc_no": "LOAN-A", "nature": "mortgage", "refers_to": []},
                            {"doc_no": "R-1", "nature": "receipt", "refers_to": []},
                            {"doc_no": "9/2010", "nature": "receipt", "refers_to": []}])
    status = {l["doc_no"]: l["closed_by"] for l in out["loans"]}
    assert status == {"5/2001": ["R-1 (matched by date)"], "LOAN-A": []}
    assert out["unmatched_closers"] == ["9/2010"]


def test_verdicts():
    assert loans.find_loans([])["verdict"] == "No documents could be read from this EC."
    sale = [{"doc_no": "1/2000", "nature": "sale deed", "refers_to": []}]
    assert loans.find_loans(sale)["verdict"] == "No loan (mortgage) documents in this EC."
    closed = [{"doc_no": "5/2001", "nature": "mortgage", "refers_to": []},
              {"doc_no": "6/2002", "nature": "release", "refers_to": ["5/2001"]}]
    assert loans.find_loans(closed)["verdict"] == "All loans in this EC have a matching receipt/release."


def test_unmatched_receipt_is_listed():
    out = loans.find_loans([{"doc_no": "9/2010", "nature": "receipt", "refers_to": ["1/1999"]}])
    assert out["unmatched_closers"] == ["9/2010"] and out["open_loans"] == 0


def test_missing_and_unreadable_pdf(tmp_path):
    from core.errors import FetchError

    with pytest.raises(FetchError) as e:
        loans.analyse(str(tmp_path / "nope.pdf"))
    assert e.value.status_code == 404
    blank = tmp_path / "blank.pdf"
    blank.write_bytes(make_pdf(["x"]))
    with pytest.raises(FetchError) as e:
        loans.analyse(str(blank))
    assert e.value.status_code == 422


def test_json_from_ai_reply():
    reply = '{"entries":[{"doc_no":"12/2001","nature":"Mortgage","refers_to":"see 5/1999"},{"nature":"x"}]}'
    out = loans._json_from(reply)
    assert out == [{"doc_no": "12/2001", "date": "", "nature": "Mortgage", "executant": "", "claimant": "",
                    "amount": "", "extent": "", "refers_to": ["5/1999"], "surveys": []}]


MARK_LINES = [
    "ENCUMBRANCE CERTIFICATE  Village Padappai",
    "1 120/1990 12-03-1990 Sale Deed Rs. 50000 RAMU KUMAR Survey No./ : 148",
    "2 1234/2015 12-03-2015 Sale Deed Rs. 500000 KUMAR RAJESH Survey No./ : 148/1, 148/2",
    "Document Remarks: Referred u/s 47-A of the Indian Stamp Act",
    "3 2345/2016 10-05-2016 Simple Mortgage Rs. 300000 RAJESH ABC BANK",
    "4 3456/2018 11-06-2018 Settlement Deed RAJESH KAMALA S.No. 146/2",
]


def test_survey_numbers_are_read_per_entry(tmp_path):
    path = tmp_path / "ec.pdf"
    path.write_bytes(make_pdf(MARK_LINES))
    by_doc = {e["doc_no"]: e["surveys"] for e in loans.read_with_rules(loans.pdf_text(str(path)))}
    assert by_doc["120/1990"] == ["148"]
    assert by_doc["1234/2015"] == ["148/1", "148/2"]
    assert by_doc["2345/2016"] == []                      # no survey label: nothing read, never a guess


@pytest.mark.parametrize("block,expected", [
    ("Survey No./ : 148/1A, 148/2 and 149", ["148/1A", "148/2", "149"]),
    ("S.No. 280A / 2b", ["280A/2B"]),
    ("புல எண் : 146/2", ["146/2"]),
    ("Survey No: 148 Doc 1234/2015", ["148"]),
    ("Survey No: 1234/2015", []),                          # a document number after the label is dropped
    ("Plot No 12, Door No 4/5", []),
])
def test_surveys_in(block, expected):
    assert loans.surveys_in(block) == expected


@pytest.mark.parametrize("text,hit", [
    ("Referred u/s 47-A of the Indian Stamp Act", True),
    ("Sec. 47 (A) proceedings", True),
    ("Section 47A", True),
    ("47-A of the Indian Stamp Act", True),
    ("பிரிவு 47(அ) கீழ்", True),
    ("Survey No 47A, 147-A Street", False),                # a survey or door number is not a remark
    ("Section 47 of the Registration Act", False),
])
def test_section_47a_pattern(text, hit):
    assert bool(loans.section_47a(text, [])) == hit


def test_section_47a_names_the_entry_it_sits_under(tmp_path, monkeypatch):
    monkeypatch.delenv("EC_USE_AI", raising=False)
    path = tmp_path / "ec.pdf"
    path.write_bytes(make_pdf(MARK_LINES))
    out = loans.analyse(str(path))
    assert [x["doc_no"] for x in out["stamp_47a"]] == ["1234/2015"]
    assert "47-A" in out["stamp_47a"][0]["text"]
    assert loans.analyse(str(path))["entries"][0]["surveys"] == ["148"]


def test_ai_entries_keep_their_surveys():
    from services.ec_loans.json_from import entries_from
    got = entries_from([{"doc_no": "1/2020", "surveys": "148 / 1, 148/2"}, {"doc_no": "2/2020"}])
    assert [e["surveys"] for e in got] == [["148/1", "148/2"], []]


@pytest.mark.parametrize("block, want", [
    ("Sale 1234/2005 Survey No./ : 148/1 Extent : 0.24.00 Hect Boundaries", "0.24.00 Hect"),
    ("Property: S.No. 146/2, Extent: 2,400 Sq.Ft. East: road", "2,400 Sq.Ft"),
    ("Extent - 50 cents of punjai land", "50 cents"),
    ("பரப்பு: 1.5 ஏக்கர்", "1.5 ஏக்கர்"),
    ("Mortgage 12/2001 consideration Rs.50,000", ""),          # no extent label
    ("Extent : 1200 of land", ""),                             # no unit: not taken
])
def test_extent_is_read_only_after_its_label_with_a_unit(block, want):
    assert loans.extent_in(block) == want


def test_rule_reader_and_ai_reply_carry_the_extent():
    assert loans.entries_from([{"doc_no": "1/2001", "extent": "0.24.00 Hect"}])[0]["extent"] == "0.24.00 Hect"


@pytest.mark.parametrize("block,want", [
    ("Sale Deed Name of Executant(s) : 1. RAMU 2. SITA Name of Claimant(s) : KUMAR Consideration Value : Rs. 500000",
     ("RAMU, SITA", "KUMAR")),
    ("Simple Mortgage Executant(s): RAJESH KUMAR Claimant(s): STATE BANK OF INDIA Survey No: 148/1",
     ("RAJESH KUMAR", "STATE BANK OF INDIA")),
    ("விற்பனை ஆவணம் எழுதிக்கொடுத்தவர் பெயர்(கள்) : முருகன் எழுதிவாங்கியவர் பெயர்(கள்) : லக்ஷ்மி புல எண் : 146/2",
     ("முருகன்", "லக்ஷ்மி")),
    ("Name of Executant(s) : - Name of Claimant(s) : Nil Vol.No : 12",
     ("", "")),
    ("1234/2015 12-03-2015 Sale Deed Rs. 500000 RAMU KUMAR",
     ("", "")),
])
def test_parties_in_reads_only_clear_labels(block, want):
    assert loans.parties_in(block) == want


def test_read_with_rules_extracts_owner_names_from_labels():
    text = (
        "1234/2015 12-03-2015 Sale Deed "
        "Name of Executant(s): 1. RAMU KUMAR "
        "Name of Claimant(s): 1. ANITHA DEVI 2. KARTHIK "
        "Consideration Value: Rs. 500000 Survey No: 148/1"
    )
    entries = loans.read_with_rules(text)
    assert len(entries) == 1
    assert entries[0]["executant"] == "RAMU KUMAR"
    assert entries[0]["claimant"] == "ANITHA DEVI, KARTHIK"


def test_read_with_rules_extracts_owner_names_from_tnreginet_row():
    text = (
        "1483/2000 16-Mar-2000 16-Mar-2000 21-Mar-2000 Mortgage "
        "1. அர்ஜினன் 1. மணிமங்கலம் வங்கி 2625, 19 "
        "Consideration Value/கைமாற்றுத் தொகை: Rs. 30,000/- "
        "5560/2001 Mortgage 1. RAMU 1. R. KUMAR 2837, 117 3 04-Dec-2001 "
        "Consideration Value/கைமாற்றுத் தொகை: Rs. 1,04,000/-"
    )
    entries = loans.read_with_rules(text)
    by_doc = {e["doc_no"]: e for e in entries}
    assert by_doc["1483/2000"]["executant"] == "அர்ஜினன்"
    assert by_doc["1483/2000"]["claimant"] == "மணிமங்கலம் வங்கி"
    assert by_doc["5560/2001"]["executant"] == "RAMU"
    assert by_doc["5560/2001"]["claimant"] == "R. KUMAR"


@pytest.mark.parametrize("raw,want", [
    ("சரோஜா", "Saroja"),
    ("ராமாயி", "Ramayi"),
    ("செல்வராஜ்", "Selvaraj"),
    ("ஆர். சிவபிரகாசம்", "R. Sivaprakasam"),
    ("கே. முருகேசன்", "K. Murugesan"),
    ("சந்திரசேகரன்", "Chandrasekaran"),
    ("இளவரசன்", "Ilavarasan"),
    ("சிதம்பரம்", "Chidambaram"),
    ("வேதகிரி", "Vedagiri"),
    ("ஆர். ராணி", "R. Rani"),
    ("ஆர். ஜானகி", "R. Janaki"),
    ("பாரத ஸ்டேட் வங்கி", "State Bank of India"),
    ("ஸ்டேட் பேங் ஆப் இந்தியா", "State Bank of India"),
    ("ஐடிபிஐ வங்கி லிமிடெட்", "IDBI Bank Ltd."),
    ("எச்டிஎஃப்சி வங்கி லிமிடெட்", "HDFC Bank Ltd."),
    ("ஆக்ஸிஸ் வங்கி லிமிடெட்", "Axis Bank Ltd."),
    ("கோடக் மஹிந்திரா வங்கி லிமிடெட்", "Kotak Mahindra Bank Ltd."),
    ("பிஎன்பீ ஹவுசிங் பைனான்ஸ் லிமிடெட்", "PNB Housing Finance Ltd."),
    ("எல்ஐசி ஹவுசிங் ஃபைனான்ஸ் லிமிடெட்", "LIC Housing Finance Ltd."),
    ("ரெப்கோ ஹோம் ஃபைனான்ஸ் லிமிடெட்", "Repco Home Finance Ltd."),
    ("ப்ரீத்தி ப்ராபர்ட்டீஸ் மற்றும் டெவலப்பர்ஸ் அஹமதாபாத் எல் எல் பி", "Preethi Properties and Developers Ahmedabad LLP"),
])
def test_english_party_names_and_banks(raw, want):
    from services.ec_loans.ec_marks import english_party
    assert english_party(raw) == want

