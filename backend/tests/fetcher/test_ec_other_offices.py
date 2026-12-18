"""EC across office changes: the other offices that list a village, and one loan check over ECs from two offices."""
import json
import sys

import _targets
import pytest
from fixtures.ec_pdf import make_pdf

ec = _targets.load("ec_service")
loans = _targets.load("ec_loans")
index_mod = sys.modules["services.ec_service.hierarchy.build_village_index"]
path_mod = sys.modules["services.ec_service.hierarchy.village_cache_path"]

NEW = ["Padappai", "Erumaiyur", "Manimangalam", "Karasangal", "Serappanancheri", "Orathur"]
OLD = ["Padappai", "Erumaiyur", "Manimangalam", "Karasangal", "Tambaram", "Mudichur", "Perungalathur", "Selaiyur"]
FAR = ["Agaram", "Padappai", "Arasur", "Chithur", "Duraiyur", "Kilakaranai", "Melakaranai", "Puthur", "Vadakkur",
       "Therkur", "Kizhpakkam", "Melpakkam", "Vengur", "Kalpakkam", "Mamallapuram", "Kovalam", "Muttukadu",
       "Nemmeli", "Thiruvidanthai", "Kelambakkam", "Pudupakkam"]  # a namesake Padappai among unrelated villages
CLOSED = ["Agaram", "Arasur", "Chithur", "Duraiyur", "Kilakaranai"]

HIER = {"z1": {"label": "Chengalpattu", "districts": {
    "d1": {"label": "Chennai South", "sros": {"20062:1": {"label": "Padappai"}}},
    "d2": {"label": "Tambaram", "sros": {"20053:1": {"label": "Tambaram Joint 1"}}},
    "d3": {"label": "Chengalpattu", "sros": {"20088:1": {"label": "Acchirapakkam"},
                                             "20091:0": {"label": "Chittamur_Closed"}}}}}}


@pytest.fixture
def cache(tmp_path, monkeypatch):
    lists = {("z1", "d1", "20062:1"): NEW, ("z1", "d2", "20053:1"): OLD, ("z1", "d3", "20088:1"): FAR,
             ("z1", "d3", "20091:0"): CLOSED}
    monkeypatch.setattr(index_mod, "VILLAGE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(path_mod, "VILLAGE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(index_mod, "get_hierarchy", lambda: HIER)
    monkeypatch.setattr(index_mod, "_village_index", None)
    for (z, d, s), names in lists.items():
        rows = [{"value": f"{s}-{i}", "label": n} for i, n in enumerate(names)]
        with open(path_mod._village_cache_path(z, d, s), "w", encoding="utf-8") as f:
            json.dump(rows, f)
    return lists


def test_the_old_office_of_a_moved_village_is_found(cache):
    out = ec.other_offices("z1", "d1", "20062:1", "20062:1-0")
    assert out["village"] == "Padappai" and out["listed"] is True
    assert [(o["sro"], o["district"], o["village_code"], o["closed"], o["shared_villages"]) for o in out["offices"]] == [
        ("Tambaram Joint 1", "Tambaram", "20053:1-0", False, 4)]


def test_it_works_both_ways_and_by_name(cache):
    out = ec.other_offices("z1", "d2", "20053:1", village="padappai")
    assert [o["sro"] for o in out["offices"]] == ["Padappai"]


def test_a_namesake_in_an_unrelated_office_is_left_out(cache):
    # Acchirapakkam also lists a Padappai, but shares only that one village with Padappai's office
    assert "Acchirapakkam" not in [o["sro"] for o in ec.other_offices("z1", "d1", "20062:1", "20062:1-0")["offices"]]


def test_a_closed_office_is_marked(cache):
    out = ec.other_offices("z1", "d3", "20088:1", village="Arasur")
    assert [(o["sro"], o["closed"]) for o in out["offices"]] == [("Chittamur_Closed", True)]


def test_a_village_only_one_office_lists_gets_none(cache):
    assert ec.other_offices("z1", "d1", "20062:1", village="Orathur")["offices"] == []
    assert ec.other_offices("z1", "d1", "20062:1", village="Nowhere") == {"village": "Nowhere", "listed": False,
                                                                         "offices": []}


OLD_EC = [
    "ENCUMBRANCE CERTIFICATE  Survey No 148  Village Padappai",
    "Sl Doc No/Year Reg Date Nature of Document Amount Executant Claimant",
    "1 812/1988 12-03-1988 Sale Deed Rs. 50000 RAMU KUMAR",
    "2 1150/1990 10-05-1990 Simple Mortgage Rs. 30000 KUMAR ABC BANK",
]
NEW_EC = [
    "ENCUMBRANCE CERTIFICATE  Survey No 148  Village Padappai",
    "Sl Doc No/Year Reg Date Nature of Document Amount Executant Claimant",
    "1 77/1996 11-06-1996 Mortgage Receipt for document 1150/1990 ABC BANK KUMAR",
    "2 2345/2016 10-05-2016 Sale Deed Rs. 900000 KUMAR SITA",
]


def test_loans_are_matched_across_the_two_offices(tmp_path, monkeypatch):
    monkeypatch.delenv("EC_USE_AI", raising=False)
    old, new = tmp_path / "old.pdf", tmp_path / "new.pdf"
    old.write_bytes(make_pdf(OLD_EC))
    new.write_bytes(make_pdf(NEW_EC))
    alone = loans.analyse(str(old))
    assert alone["open_loans"] == 1                           # the release is only in the new office's EC
    out = loans.analyse_joined([(str(new), "Padappai"), (str(old), "Tambaram Joint 1")])
    assert out["open_loans"] == 0 and out["loans"][0]["closed_by"] == ["77/1996"]
    assert out["offices"] == ["Padappai", "Tambaram Joint 1"] and out["method"] == "rules"
    assert [(e["doc_no"], e["office"]) for e in out["entries"]] == [     # oldest first, whichever office
        ("812/1988", "Tambaram Joint 1"), ("1150/1990", "Tambaram Joint 1"), ("77/1996", "Padappai"), ("2345/2016", "Padappai")]


def test_a_missing_pdf_fails_the_joined_check(tmp_path):
    with pytest.raises(Exception, match="no longer available"):
        loans.analyse_joined([(str(tmp_path / "gone.pdf"), "Padappai")])


def test_the_joined_request_takes_only_session_ids():
    import importlib
    from pydantic import ValidationError
    routes = importlib.import_module("routes.ec_routes")
    ok = routes.JoinedLoansRequest(parts=[{"session_id": "0f8fad5b-d9cb-469f-a165-70867728950e", "office": "Padappai"}])
    assert ok.parts[0].office == "Padappai"
    for bad in ({"session_id": "../../etc/passwd", "office": "x"}, {"session_id": "0f8fad5b-d9cb-469f-a165-70867728950e",
                                                                     "office": ""}):
        with pytest.raises(ValidationError):
            routes.JoinedLoansRequest(parts=[bad])
    with pytest.raises(ValidationError):
        routes.JoinedLoansRequest(parts=[])
