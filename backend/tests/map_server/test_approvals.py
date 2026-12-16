"""Approvals from the TNRERA registers: reading survey numbers, villages and the approving office from the record
texts, and matching a plot. The texts are copied from real registrations; the records file is written per test."""
import json

import _targets  # noqa: F401  (puts backend/ on the path)
import pytest
from approvals import Approvals, authority, key, surveys, villages


@pytest.mark.parametrize("text, want", [
    ("comprised in S.Nos. 29 , 30/1A1A , 30/1B , 31/2A of Padappai Village",
     [("29", ""), ("30", "1A1A"), ("30", "1B"), ("31", "2A")]),
    ("comprised in Survery No.40/4A, 4B1, 41/1B, 2B and 6A of M.Pudupatti East",
     [("40", "4A"), ("40", "4B1"), ("41", "1B"), ("41", "2B"), ("41", "6A")]),
    ("S.No. 631 / 6B of Kurudampalayam Village", [("631", "6B")]),
    ("comprised in S.F.No: 61/2A, 61/3 & 89/1B of Rangopanditha Agraharam Village", [("61", "2A"), ("61", "3"), ("89", "1B")]),
    ("S.No.122/2, 124/2 (Pt) (Document) and T.S.No.6553/1, Block No.141 of T.Nagar Village", [("122", "2"), ("124", "2")]),
    ("T.S.No. 33/7,33/8 TS Ward No. 37, Block No.3, S.No. 472pt of Singanallur Village", [("472", "")]),
    ("Survey Number: 534/4A2 of Kathiyavadi Village/Panchayat", [("534", "4A2")]),
])
def test_survey_numbers_are_read_from_the_description(text, want):
    assert surveys(text) == want


def test_village_names_and_spellings():
    assert villages("S.Nos. 483/1B of Sholavaram Village , Ponneri Taluk") == {key("Sholavaram")}
    assert villages("S.No. 534/4A2 of Kathiyavadi Village/Panchayat, Arcot") == {key("Kathiyavadi")}
    assert key("Kancheepuram") == key("Kanchipuram") and key("Thiruvallur") == key("Tiruvallur")


@pytest.mark.parametrize("text, want", [
    ("The Deputy Director , T&CP , Kancheepuram District has approved the layout No. 71/2026",
     ("DTCP", "Deputy Director, T&CP, Kancheepuram District")),
    ("The Assistant Director, T & CP, Namakkal District approved the layout No.9/2024", ("DTCP", "Assistant Director, T&CP, Namakkal District")),
    ("The CMDA issued planning permission No.OL-PPD/LO/0186/2025", ("CMDA", "CMDA")),
    ("The President, Padappai Village Panchayat approved the layout", None),
])
def test_the_approving_office(text, want):
    assert authority(text) == want


def record(number, details, approval, year="2026"):
    return {"authority": "RERA", "number": number, "title": number, "kind": "Layout", "date": "23-03-2026",
            "year": year, "details": details, "approval": approval, "promoter": "A person's name"}


@pytest.fixture
def approvals(tmp_path):
    recs = [
        record("TNRERA/1/LO/2966/2026", "Registration for layout comprised in S.Nos. 29 , 30/1A1A , 30/1B of Padappai "
               "Village, Kundrathur Taluk, Kancheepuram District.",
               "The Deputy Director , T&CP , Kancheepuram District has approved the layout No. 71/2026."),
        record("TNRERA/1/LO/2735/2026", "Layout comprised in Survey No. 49/2A, 52/2B2A of Padappai Village, Kundrathur "
               "Taluk, Kancheepuram District.", "The Deputy Director, T&CP, Kancheepuram District, approved the Layout."),
        record("TNRERA/9/LO/0001/2025", "Layout comprised in S.No. 30/1B of Padappai Village, Some Taluk, Salem District.",
               "The Assistant Director, T&CP, Salem District approved the layout.", year="2025"),
        {"authority": "CMDA", "number": "CMDA/PP/1", "details": "", "approval": ""},
    ]
    (tmp_path / "rera_cmda_records.json").write_text(json.dumps({"generatedAt": "2026-12-07T10:00:00Z", "records": recs}))
    return Approvals([str(tmp_path)])


def test_a_survey_in_a_registered_layout(approvals):
    r = approvals.check("Padappai", "Kancheepuram", "30", "1")
    assert r["status"] == "ok" and r["village_projects"] == 2           # the Salem district namesake is left out
    (p,) = r["projects"]
    assert p["number"] == "TNRERA/1/LO/2966/2026" and p["surveys"] == ["30/1A1A", "30/1B"]
    assert "71/2026" in p["approval"] and "promoter" not in p             # no personal names reach the report
    assert r["authority"] == {"body": "DTCP", "office": "Deputy Director, T&CP, Kancheepuram District", "count": 2,
                              "of": 2, "bodies": {"DTCP": 2}}
    assert r["source"] == "TNRERA registers of layouts and buildings (2025 to 2026)" and r["dataset_date"] == "2026-12-07"


def test_a_survey_no_registration_names_still_gets_the_village_authority(approvals):
    r = approvals.check("Paddappai", "Chengalpattu", "148", "1")      # another spelling; the district split in 2019
    assert r["projects"] == [] and r["authority"]["body"] == "DTCP" and r["village_projects"] == 2
    assert approvals.check("Padappai", "Kancheepuram", "30", "2A")["projects"] == []   # another sub-division


def test_a_village_with_no_registration_and_no_data(approvals, tmp_path):
    r = approvals.check("Vilathuppatti", "Pudukkottai", "368", "")
    assert r["status"] == "ok" and r["village_projects"] == 0 and r["authority"] is None
    assert Approvals([str(tmp_path / "none")]).check("Padappai", "Kancheepuram", "30", "") == {"status": "not_loaded"}
