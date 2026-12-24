"""The old survey number on an A-Register extract, and the land revenue (kist) on an uploaded patta."""
from unittest.mock import patch

import _targets  # noqa: F401  (puts the fetcher on the path)
from services import a_register_service as areg
from services import uploads


def test_old_survey_from_a_labelled_column_for_this_survey():
    rows = [
        ["புல எண்", "உட்பிரிவு", "பழைய புல எண்", "ரயத்துவாரி / அரசு", "பரப்பு"],
        ["148", "1", "62/1", "ரயத்துவாரி", "0 - 12.00"],
        ["148", "2", "62/2", "ரயத்துவாரி", "0 - 08.00"],
    ]
    assert areg.old_survey({}, rows, "", "148", "2") == "62/2"
    assert areg.old_survey({}, rows, "", "148", "1") == "62/1"


def test_old_survey_from_a_field_or_the_text():
    assert areg.old_survey({"Old S.No": " 62 / 1A "}, [], "") == "62/1A"
    assert areg.old_survey({}, [], "District: Ariyalur\nபழைய புல எண் : 235/1 பரப்பு 0 - 48.50") == "235/1"
    assert areg.old_survey({}, [], "Old Survey No. 17") == "17"


def test_no_label_no_old_survey():
    rows = [["புல எண்", "உட்பிரிவு", "பரப்பு"], ["148", "1", "0 - 12.00"]]
    assert areg.old_survey({}, rows, "148 1 0 - 12.00 ரயத்துவாரி", "148", "1") == ""
    assert areg.old_survey({"Old S.No": "not known"}, [], "") == ""
    # a column of other surveys is not read for this one when it names none of them
    rows = [["புல எண்", "பழைய புல எண்"], ["150", "70"], ["151", "71"]]
    assert areg.old_survey({}, rows, "", "148", "") == ""


def test_submit_adds_the_old_survey_to_the_land_reading():
    found = {"status": "success", "raw_text": "Rayatwari land", "fields": {"பழைய புல எண்": "62/1"}, "rows": []}
    with patch.object(areg.view_patta_service, "submit_captcha", return_value=found):
        res = areg.submit_captcha({"areg_survey": ("148", "1")}, "sid", "abc")
    assert res["land"]["verdict"] == "private"
    assert res["land"]["old_survey"] == "62/1"
    with patch.object(areg.view_patta_service, "submit_otp", return_value={"status": "success", "raw_text": "x"}):
        assert "old_survey" not in areg.submit_otp({}, "sid", "123456")["land"]


def test_uploaded_patta_keeps_the_kist_after_the_extent():
    text = (
        "Patta No : 1185\nபுல எண் உட்பிரிவு புன்செய் நன்செய் மற்றவை குறிப்புரைகள்\n"
        "235 1B 0 - 48.50 1.50 -- -- -- -- ---- ------\n"
        "236 2 0 - 10.00 Punjai\n"
    )
    out = uploads.read_patta_text(text)
    assert out["rows"][0] == ["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type", "Kist (Rs)"]
    assert out["rows"][1] == ["235", "1B", "0 - 48.50", "", "1.50"]
    assert out["rows"][2] == ["236", "2", "0 - 10.00", "Punjai (dry)"]


def test_uploaded_patta_without_kist_keeps_four_columns():
    out = uploads.read_patta_text("Patta No : 9\n148 1 0 - 12.00 Punjai\n")
    assert out["rows"] == [["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type"], ["148", "1", "0 - 12.00", "Punjai (dry)"]]


def test_uploaded_tngis_patta_row_and_missing_upload_dir(tmp_path, monkeypatch):
    out = uploads.read_patta_text("ப'டா எ\x17: 100\n1 102 - 2A 0 15.00 01 30 - 14-06-2001\n")
    assert out["fields"]["Patta number"] == "100"
    assert out["rows"][1] == ["102", "2A", "0 - 15.00", ""]
    assert out["surveys"] == ["102/2A"]

    target_dir = tmp_path / "missing_uploads"
    monkeypatch.setattr(uploads, "UPLOAD_DIR", str(target_dir))
    monkeypatch.setattr(
        uploads,
        "_text_of",
        lambda p: "District: Kanchipuram Taluk: Kundrathur Village: Sirumathur\nPatta No : 100\n1 102 - 2A 0 15.00 01 30\n",
    )
    res = uploads.analyse_patta("sid-1", b"%PDF-1.4\n", uploads.PDF_MIME, "Patta.pdf")
    assert target_dir.is_dir()
    assert res["patta"]["fields"]["Patta number"] == "100"
    assert res["patta"]["surveys"] == ["102/2A"]
