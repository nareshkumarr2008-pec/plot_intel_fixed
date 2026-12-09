import sys
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = str(Path(__file__).resolve().parents[1])
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

import _targets  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from core.errors import FetchError  # noqa: E402
from services import a_register_service as a_register  # noqa: E402
from services.eservices_shared.open_form import check_portal_maintenance  # noqa: E402

shared = _targets.load("eservices_shared")


class ARegisterFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def test_maintenance_page_raises_503_immediately(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.set_content(
            "<div>Website Under Emergency Maintenance</div>"
            "<p>The website is expected to be back online by 10-12-2026 20:00 Hrs IST.</p>"
        )
        with self.assertRaises(FetchError) as cm:
            check_portal_maintenance(page)
        self.assertEqual(cm.exception.status_code, 503)
        self.assertIn("10-12-2026 20:00 Hrs IST", str(cm.exception))
        ctx.close()

    def test_meta_refresh_redirect_to_maintenance_fails_immediately_without_timeout(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.set_content(
            """
            <h3>Redirecting, please wait</h3>
            <script>
              setTimeout(() => {
                document.body.innerHTML = '<div>Website Under Emergency Maintenance. The website is expected to be back online by 10-12-2026 20:00 Hrs IST.</div>';
              }, 300);
            </script>
            """
        )
        with self.assertRaises(FetchError) as cm:
            shared.open_form(ctx, page, "View A-Register Extract")
        self.assertEqual(cm.exception.status_code, 503)
        self.assertIn("emergency maintenance", str(cm.exception).lower())
        ctx.close()

    def test_open_form_uses_openMenu_even_with_language_modal(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.set_content(
            """
            <div id="langWelcomeOverlay">
              <button id="chooseEnglish" onclick="document.documentElement.classList.add('lang-en')">English</button>
            </div>
            <div id="host"></div>
            <script>
              window.openMenu = function(id) {
                window.__pickedMenu = id;
                document.getElementById('host').innerHTML = '<select id="districtCode"><option value="1">Thiruvallur</option></select>';
              };
            </script>
            """
        )
        out = shared.open_form(ctx, page, "View A-Register Extract")
        self.assertEqual(out, page)
        self.assertEqual(page.evaluate("() => window.__pickedMenu"), 2)
        self.assertTrue(page.evaluate("() => document.documentElement.classList.contains('lang-en')"))
        ctx.close()

    def test_open_form_flexible_legacy_areg_link(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.set_content(
            """
            <a href="#" onclick="document.body.innerHTML += '<select id=districtCode></select>'; return false;">
              View A-Register Extract - (Rural / Natham)
            </a>
            """
        )
        out = shared.open_form(ctx, page, "View A-Register Extract")
        self.assertEqual(out, page)
        self.assertEqual(page.locator("#districtCode").count(), 1)
        ctx.close()

    def test_a_register_passes_areg_labels_and_classifies_burial(self):
        land = a_register.classify("பயன்பாடு: மயானம் (burial ground)")
        self.assertEqual(land["verdict"], "restricted")
        self.assertIn("burial", land["flags"])

        with patch.object(
            a_register.view_patta_service,
            "submit_otp",
            return_value={"status": "success", "raw_text": "Rayatwari land"},
        ) as mock_otp:
            res = a_register.submit_otp({}, "sid-1", "123456")
        self.assertEqual(mock_otp.call_args.kwargs["record_label"], "A-Register")
        self.assertEqual(mock_otp.call_args.kwargs["pdf_title"], "A-Register Extract")
        self.assertEqual(res["land"]["verdict"], "private")


if __name__ == "__main__":
    unittest.main()
