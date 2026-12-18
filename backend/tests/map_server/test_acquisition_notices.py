"""Land acquisition notices: reading gazette issues (tools/build_acquisition_notices.py) and matching a plot to them
(acquisition.py). The issue texts follow the layouts of real Tamil Nadu gazette issues; names and numbers are made up."""
import json
import sys

import _targets
from acquisition import AcquisitionNotices, village_keys
from approvals import key

sys.path.insert(0, str(_targets.REPO / "tools"))
import build_acquisition_notices as ban  # noqa: E402

ISSUE = {"no": "764", "date": "2025-11-21", "part": "Part VI - Section 1", "href": "extraordinary/2025/764_Ex_VI_1_2025.pdf"}

# RFCTLARR declaration, one row, the survey number wrapped after its slash (as pypdf reads the table)
RFCTLARR = """THE COMMISSIONER OF LAND ADMINISTRATION AND THE DISTRICT COLLECTOR
ACQUISITION OF LAND IN CHENGALPATTU DISTRICT
Under Section 19(2) of the Right to Fair Compensation and Transparency in Land Acquisition,
Rehabilitation and Resettlement Act, 2013
FORM-VI
DECLARATION
No. VI(1)/637(b)/2025.
Whereas, it appears to the Government that a total of 0.32.0 Ares of land is required in the Kilambakkam Village of
Vandalur Taluk at Chengalpattu District for a public purpose, namely, in Construction of Sky Walk between Kilambakkam
Bus Terminus and the Railway Station.
Schedule
Chengalpattu District, Vandalur Taluk, Kilambakkam Village.
Sl.
No.
Survey /
sub
division
(1) (2) (3) (4) (5) (6) (7) (8)
1 158A/
1A1
Dry 0.59.0 0.32.0 159A/
1A
158A/
1A2
Owner A
Total 0.59.0 0.32.0
"""

# TN Industrial Purposes Act notice: two villages, rows "serial survey class extent", then an extent-first layout
INDUSTRIAL = """NOTICE UNDER SECTION 3(1) OF TAMIL NADU ACQUISITION OF LAND FOR
INDUSTRIAL PURPOSES ACT, 1997
Whereas the lands specified in the schedule below are needed for Industrial Purposes, to wit, for the Expansion of
Mine-I for NLC Project and having already been decided ...
Notification No. VI(1)/41(a)/2026.
Under sub-section (1) of section 3 of the Tamil Nadu Acquisition of Land for Industrial Purposes Act, 1997 the Governor
hereby acquires the lands specified in the schedule below.
THE SCHEDULE
Cuddalore District, Vridhachalam Taluk, Gangaikondan Village
SI. Survey Type of Land
1. 374/1 Ryotwari /
Dry
 0.01.50 150 Nil Owner B
2. 374/2A Ryotwari / Wet 0.07.00 383 Nil Owner C
Cuddalore District, Vridhachalam Taluk,
45.Kathazhai Village.
1 44/1A 0.0315 0.0315 Natham Owner D
2 44/2 Part 0.0100 0.0050 Dry Owner E
"""

# TN Highways Act errata, preamble place only (no schedule heading)
HIGHWAYS = """ERRATA TO NOTICE UNDER SUB-SECTION (1) OF SECTION 15 OF THE TAMIL NADU HIGHWAYS ACT, 2001
In the notice published in the Tamil Nadu Government Gazette, the lands in No.51.Kannikulam Village, Uthiramerur Taluk
of Kancheepuram District for the Highways purpose to wit to “Formation of Link Road” shall be read as follows.
"""


# LA Act 1894 schedule of 2009: comma before "Taluk", one paragraph per survey, neighbours "bounded ... by S.No."
OLD_1894 = """Under sub-section (4) of Section 17 of the Land Acquisition Act, 1894, the Governor of Tamil Nadu directs ...
SCHEDULE
Tirunelveli District, Tirunelveli, Taluk,
Manimoortheeswaram Village.
Ryotwari, wet,  S.No. 39-1B2 (Part), belongs to Owner F, bounded on the north by
S.No. 39-2 (Part), east by S.No. 39-1C (Part), south by Corporation Road and west by S.No. 39-1B2
(Part)-0.01.00 hectare.
Ryotwari, wet, S.No. 39-1C (Part), belongs to Owner G, bounded on the north by S.No. 39-3-0.08.00 hectare.
Ryotwari, dry land, R.S.No.40-2, belonging to Owner J, bounded on the north by R.S. No. 41-0.02.0 hectare.
Ryotwari Dry S. No.42-1C  now, sub-divided as 42-1C2, belonging to Owner K-0296.0 Square Metres.
Dry - S.No. 43/1 Name of the Land Owners/Persons Interested - Owner L - 1.40.5 hectare.
Block-8, T.S.No. 44/2, Registered holder Owner M classified as Ryotwari Manai, bounded on the north by T.S.No.  44/1.
"""

# NLC notice of 2013: "No. 3," before a village name that wraps, rows classed "R. Dry"
NLC = """NOTICE UNDER SUB-SECTION (1) OF SECTION 3 OF THE TAMIL NADU ACQUISITION OF LAND FOR INDUSTRIAL PURPOSES ACT, 1997
THE SCHEDULE
Cuddalore District, Chidambaram Taluk, No. 3, Valayamadevi
Keelpathy Village.
1. 163/1 R. Dry 0.34.0 1387 Owner H
2. 163/2A R. Dry 0.33.0 1072 Owner I
"""

# 2015 and 2020 tables: the survey before and after the sub-division made for the acquisition
SPLIT = """Kancheepuram District, Thirukkalkundram Taluk, Pulleri Village.
1 66/1B 66/1B2 0.14.0 Dry 0.0876 Vacant 386, Owner N
2. 395/19A 395/20 0.39.50 R.Wet 00009 Vacant 156.Owner O
3 396/11 396/11B 00728 Natham 0.0028 Compound wall 357, Owner P
"""

# preamble only, village first: "situated in No. 4. Madipakkam I Village, Sozhinganallur Taluk, Kancheepuram District"
VILLAGE_FIRST = """The Government of Tamil Nadu having been satisfied that the land specified in the schedule below and situated in
No. 4. Madipakkam I Village, Sozhinganallur Taluk,
Kancheepuram District having already been decided ... under Section 6 of the Land Acquisiton Act, 1894
"""

def test_index_rows_keeps_the_acquisition_issues_once():
    page = """<table>
    <tr><td>764</td><td>21-11-2025</td><td>Part VI - Section 1</td><td>Notifications</td>
        <td>THE COMMISSIONER OF LAND ADMINISTRATION--ACQUISITION OF LANDS--Declaration</td>
        <td><a href="extraordinary/2025/764_Ex_VI_1_2025.pdf">764_Ex_VI_1_2025.pdf</a></td></tr>
    <tr><td>764</td><td>21-11-2025</td><td>Part VI - Section 1</td><td>Acquisition</td>
        <td><a href="extraordinary/2025/764_Ex_VI_1_2025.pdf">again</a></td></tr>
    <tr><td>765</td><td>21-11-2025</td><td>Part II - Section 2</td><td>Transfer of officers</td>
        <td><a href="extraordinary/2025/765_Ex_II_2_2025.pdf">765</a></td></tr></table>"""
    rows = ban.index_rows(page)
    assert [r["href"] for r in rows] == ["extraordinary/2025/764_Ex_VI_1_2025.pdf"]
    assert rows[0]["date"] == "2025-11-21" and rows[0]["part"] == "Part VI - Section 1" and rows[0]["no"] == "764"
    assert ban.pdf_url("extraordinary/2015/216-Ex-II 2.pdf").endswith("/extraordinary/2015/216-Ex-II%202.pdf")


def test_reads_an_rfctlarr_declaration():
    [r] = ban.read_issue(RFCTLARR, ISSUE)
    assert (r["d"], r["t"], r["v"]) == ("Chengalpattu", "Vandalur", "Kilambakkam")
    assert r["s"] == ["158A/1A1"] and r["rows_read"]          # the boundary columns' surveys are not rows
    assert r["act"] == "RFCTLARR Act 2013" and r["sec"] == "section 19(2)" and r["kind"] == "declaration"
    assert r["purpose"].startswith("Construction of Sky Walk between Kilambakkam")
    assert r["no"] == "VI(1)/637(b)/2025" and r["date"] == "2025-11-21" and r["issue"] == "764"
    assert r["url"] == "https://www.stationeryprinting.tn.gov.in/extraordinary/2025/764_Ex_VI_1_2025.pdf"
    assert "Owner" not in json.dumps(r)


def test_reads_both_village_schedules_of_an_industrial_notice():
    a, b = ban.read_issue(INDUSTRIAL, ISSUE)
    assert a["v"] == "Gangaikondan" and a["s"] == ["374/1", "374/2A"]
    assert b["v"] == "Kathazhai" and b["t"] == "Vridhachalam" and b["s"] == ["44/1A", "44/2"]
    for r in (a, b):
        assert r["act"] == "TN Acquisition of Land for Industrial Purposes Act 1997"
        assert r["sec"] == "section 3(1)" and r["kind"] == "notice"
        assert r["purpose"] == "Expansion of Mine-I for NLC Project"
        assert r["no"] == "VI(1)/41(a)/2026"


def test_a_notice_with_no_schedule_still_names_its_village():
    [r] = ban.read_issue(HIGHWAYS, ISSUE)
    assert (r["d"], r["t"], r["v"]) == ("Kancheepuram", "Uthiramerur", "Kannikulam")
    assert r["s"] == [] and not r["rows_read"]
    assert r["act"] == "TN Highways Act 2001" and r["sec"] == "section 15(1)" and r["kind"] == "errata"
    assert r["purpose"] == "Formation of Link Road"


def test_older_layouts():
    [r] = ban.read_issue(OLD_1894, ISSUE)
    assert (r["d"], r["t"], r["v"]) == ("Tirunelveli", "Tirunelveli", "Manimoortheeswaram")
    assert r["s"] == ["39/1B2", "39/1C", "40/2", "42/1C", "43/1", "44/2"]  # not the neighbours
    [r] = ban.read_issue(NLC, ISSUE)
    assert r["v"] == "Valayamadevi Keelpathy" and r["s"] == ["163/1", "163/2A"]
    [r] = ban.read_issue(SPLIT, ISSUE)
    assert r["s"] == ["66/1B", "66/1B2", "395/19A", "395/20", "396/11", "396/11B"]
    [r] = ban.read_issue(VILLAGE_FIRST, ISSUE)
    assert (r["d"], r["t"], r["v"]) == ("Kancheepuram", "Sozhinganallur", "Madipakkam I")

def test_village_keys():
    assert village_keys("Valathur-B") == village_keys("Valathur B")
    assert {key("Pattabiram"), key("Thandurai")} <= village_keys("Thandurai (Pattabiram)")
    assert village_keys("Purasawalkam · village 199 (rev. 2/2/199)") == village_keys("Purasawalkam")
    assert village_keys("Marukalkurichi (R)") == village_keys("Marukalkurichi")
    assert village_keys("No. 90 Kannigaipair") == village_keys("Kannigaipair")
    assert village_keys("Perumanallur - III") != village_keys("Perumanallur")


def write(tmp_path, notices):
    (tmp_path / "acquisition_notices.json").write_text(json.dumps(
        {"built": "2026-12-18", "years": ["2008", "2026"], "notices": notices}), encoding="utf-8")
    return AcquisitionNotices(str(tmp_path))


def notice(v="Kathazhai", d="Cuddalore", s=("44/1A", "44/2"), rows_read=True, kind="notice", date="2025-01-10", **kw):
    return {"d": d, "t": "Vridhachalam", "v": v, "s": list(s), "rows_read": rows_read, "act": "TN Highways Act 2001",
            "sec": "section 15(1)", "kind": kind, "purpose": "Widening of SH-64", "no": "VI(1)/1/2025", "date": date,
            "issue": "1", "url": "https://example/1.pdf", **kw}


def test_a_plot_whose_survey_a_notice_lists(tmp_path):
    A = write(tmp_path, [notice(), notice(s=("90/1",), date="2024-05-01", purpose="Bypass"),
                         notice(s=(), rows_read=False, date="2023-01-01"),
                         notice(d="Thanjavur", s=("44/1A",))])        # a namesake village in another district
    r = A.check("Kathazhai", "Cuddalore", "44", "1A")
    assert r["status"] == "ok"
    assert [x["match"] for x in r["named"]] == ["44/1A"]
    assert r["named"][0]["purpose"] == "Widening of SH-64" and r["named"][0]["url"] == "https://example/1.pdf"
    assert [x["purpose"] for x in r["village"]] == ["Bypass"] and r["village_total"] == 1
    assert r["unread_total"] == 1 and not r["withdrawal_after"]
    assert "2008 to 2026" in r["source"] and r["years"] == ["2008", "2026"]


def test_sub_divisions_and_whole_surveys(tmp_path):
    A = write(tmp_path, [notice(s=("44/1A1",)), notice(s=("45",), date="2024-01-01")])
    assert A.check("Kathazhai", "Cuddalore", "44", "1A")["named"][0]["match"] == "44/1A1"   # 1A holds 1A1
    assert A.check("Kathazhai", "Cuddalore", "44", "")["named"]                             # the whole survey
    assert not A.check("Kathazhai", "Cuddalore", "44", "2")["named"]
    assert A.check("Kathazhai", "Cuddalore", "45", "3B")["named"][0]["match"] == "45"       # the notice takes all of 45


def test_a_later_withdrawal_and_a_split_district(tmp_path):
    A = write(tmp_path, [notice(d="Kancheepuram", v="Kilambakkam", s=("158A/1A1",)),
                         notice(d="Kancheepuram", v="Kilambakkam", s=(), rows_read=False, kind="withdrawal", date="2026-02-01")])
    r = A.check("Kilambakkam", "Chengalpattu", "158A", "1A1")        # Chengalpattu was split from Kancheepuram
    assert r["named"] and r["withdrawal_after"]


def test_not_loaded_without_the_file(tmp_path):
    A = AcquisitionNotices(str(tmp_path))
    assert A.check("Kathazhai", "Cuddalore", "44")["status"] == "not_loaded"
    assert "not loaded" in A.stats()
