import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _targets  # noqa: F401
from services import rera_cmda_service
from services.rera_cmda_service import filter_records, parse, safe_url

CMDA = {
    "id": "cmda-test",
    "authority": "CMDA",
    "kind": "Planning permissions",
    "url": "https://www.cmdachennai.gov.in/OnlinePPAApprovalDetails/2026.html",
}
RERA = {
    "id": "rera-test",
    "authority": "RERA",
    "kind": "Building",
    "url": "https://rera.tn.gov.in/registered-building/tn",
}


class ReraCmdaTests(unittest.TestCase):
    def test_cmda_resolves_base_href_and_rejects_external_links(self):
        html = (
            '<base href="../"><table><tr><td>1</td><td>CMDA/PP/NHRB/N/0624/2026</td><td>OL-03853</td>'
            '<td>29-11-2026</td><td>Non High Rise Buildings</td><td><a href="pdfs/plan.pdf">Approved<br>Plan</a></td>'
            '<td><a href="https://evil.example/file">Bad</a></td><td></td><td></td></tr></table>'
        )
        row = parse(html, CMDA, "2026-12-07T00:00:00+00:00")[0]
        self.assertEqual(
            row["documents"],
            [{"label": "Approved Plan", "url": "https://www.cmdachennai.gov.in/pdfs/plan.pdf"}],
        )
        self.assertEqual(row["permit"], "OL-03853")

    def test_rera_keeps_unstated_status_separate_from_completion(self):
        html = (
            '<table><tr><td>1</td><td>TNRERA/29/BLG/0001/2026 dated 02-01-2026</td><td>Example promoter</td>'
            '<td>Project Name: Example &amp; Gardens<br>Survey 12, Chennai</td><td>Permission text</td>'
            '<td>21.12.2030</td><td></td><td><a href="/formcqr/example"><img src="pdf.png"></a></td><td></td></tr></table>'
        )
        row = parse(html, RERA, "2026-12-07T00:00:00+00:00")[0]
        self.assertEqual(row["title"], "Example & Gardens")
        self.assertEqual(row["status"], "Not stated")
        self.assertEqual(row["completion"], "21.12.2030")
        self.assertEqual(row["documents"][0]["label"], "Form C registration certificate")

    def test_challenge_or_changed_page_fails_not_empty_success(self):
        with self.assertRaises(ValueError):
            parse("<html>Please log in</html>", RERA, "2026-12-07")

    def test_javascript_document_url_is_not_exposed(self):
        self.assertIsNone(safe_url(CMDA["url"], "javascript:alert(1)"))

    def test_failed_refresh_preserves_last_good_records_and_timestamp(self):
        html = (
            "<table><tr><td>1</td><td>CMDA/PP/NHRB/N/0624/2026</td><td>OL-03853</td>"
            "<td>29-11-2026</td><td>Non High Rise Buildings</td><td></td><td></td><td></td><td></td></tr></table>"
        )
        source = dict(CMDA, label="Test source")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with (
                patch.object(rera_cmda_service, "DB_PATH", root / "cache" / "registry.sqlite"),
                patch.object(rera_cmda_service, "SNAPSHOT_PATH", root / "records.json"),
                patch.object(rera_cmda_service, "SOURCES", [source]),
                patch.object(rera_cmda_service.time, "sleep"),
            ):
                with patch.object(rera_cmda_service, "download", return_value=html):
                    good = rera_cmda_service.refresh()
                with patch.object(rera_cmda_service, "download", side_effect=TimeoutError("Source timed out")):
                    bad = rera_cmda_service.refresh()
                self.assertEqual(good["records"], bad["records"])
                self.assertEqual(good["sources"][0]["fetchedAt"], bad["sources"][0]["fetchedAt"])
                self.assertEqual(bad["sources"][0]["state"], "error")
                self.assertIn("timed out", bad["sources"][0]["error"])
                self.assertEqual(
                    json.loads((root / "cache" / "records.json").read_text(encoding="utf-8"))["records"],
                    good["records"],
                )
                self.assertFalse((root / "records.json").exists())

    def test_filter_records_matches_identifiers_and_terms(self):
        rows = [
            {"authority": "CMDA", "number": "CMDA/PP/LAYOUT-1/0012/2025", "permit": "OL-01737",
             "kind": "Layout", "year": "2025", "title": "Layout", "details": ""},
            {"authority": "RERA", "number": "TN/01/Building/0001/2024", "kind": "Building",
             "year": "2024", "title": "Green Garden", "promoter": "Example Promoter", "details": "Chennai, Tamil Nadu"},
        ]
        self.assertEqual(len(filter_records(rows, "CMDA", query="OL 01737")), 1)
        self.assertEqual(len(filter_records(rows, "RERA", query="OL 01737")), 0)
        self.assertEqual(len(filter_records(rows, "RERA", query="garden chennai", year="2024", kind="Building")), 1)
        self.assertEqual(filter_records(rows, "CMDA", query="not-a-real-number"), [])

    def test_export_is_capped(self):
        rows = [{"authority": "RERA", "number": f"TN/01/Building/{i:04d}/2024", "kind": "Building", "year": "2024"}
                for i in range(rera_cmda_service.EXPORT_MAX + 5)]
        snap = {"records": rows}
        with patch.object(rera_cmda_service, "_load_snapshot", return_value=snap):
            out = rera_cmda_service.export_records("RERA")
        self.assertEqual(len(out["items"]), rera_cmda_service.EXPORT_MAX)
        self.assertEqual(out["total"], rera_cmda_service.EXPORT_MAX + 5)
        self.assertTrue(out["truncated"])


if __name__ == "__main__":
    unittest.main()
