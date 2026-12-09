from datetime import date

import _targets
import pytest
from playwright.sync_api import sync_playwright

shared = _targets.load("eservices_shared")
ec = _targets.load("ec_service")


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context()
        pg = ctx.new_page()
        yield pg
        browser.close()


ESERVICES_FORM = """
<select id="districtCode"><option value="">--Select--</option>
  <option value="12">Coimbatore</option><option value="22">Pudukkottai</option></select>
<select id="talukCode"><option value="">--Select--</option></select>
<select id="villageCode"><option value="">--Select--</option></select>
<script>(function(){
const TALUK = {"22": [["14/Y","Illupur"],["11/Y","Kulathur"]], "12": [["13/Y","Perur"]]};
const VILLAGE = {"14/Y": [["036","Vilathupatty"],["025","Annavasal"]], "11/Y": [["001","Kulathur"]], "13/Y": [["012","Perur"]]};
function fill(sel, items){ sel.length = 1; (items||[]).forEach(([v,t]) => sel.add(new Option(t, v))); }
document.getElementById("districtCode").onchange = e => fill(document.getElementById("talukCode"), TALUK[e.target.value]);
document.getElementById("talukCode").onchange = e => fill(document.getElementById("villageCode"), VILLAGE[e.target.value]);
})();</script>"""


def picked(page):
    return [page.locator(s).input_value() for s in ("#districtCode", "#talukCode", "#villageCode")]


def test_fill_location_by_codes_with_suffix_variant(page):
    page.set_content(ESERVICES_FORM)
    shared.fill_location(page, {"district_code": "22", "district": "Pudukkottai",
                                "taluk_code": "14", "taluk": "Illupur",
                                "village_code": "036", "village": "Vilathuppatti"})
    assert picked(page) == ["22", "14/Y", "036"]


def test_fill_location_falls_back_to_label_and_spelling(page):
    page.set_content(ESERVICES_FORM)
    shared.fill_location(page, {"district_code": "99", "district": "pudukkottai",
                                "taluk_code": "98", "taluk": "Kulathur",
                                "village_code": "97", "village": "Kulathur"})
    assert picked(page) == ["22", "11/Y", "001"]
    page.set_content(ESERVICES_FORM)
    shared.fill_location(page, {"district_code": "22", "taluk_code": "14", "village_code": "777",
                                "village": "Vilathuppatti"})
    assert picked(page) == ["22", "14/Y", "036"]


def test_choose_option_empty_code_matches_blank_placeholder(page):
    page.set_content(ESERVICES_FORM)
    shared.choose_option(page.locator("#districtCode"), "", "Pudukkottai", "district")
    assert page.locator("#districtCode").input_value() == ""


def test_choose_option_unknown_raises_400(page):
    page.set_content(ESERVICES_FORM)
    from core.errors import FetchError

    with pytest.raises(FetchError) as e:
        shared.choose_option(page.locator("#districtCode"), "55", "Nowhere", "district")
    assert e.value.status_code == 400
    assert "not in the portal's list now" in str(e.value)


AVAILABILITY_POPUP = """
<div id="dlg">Data Availability Period for Village Vilathuppatty Annavasal Sub Registrar Office :
  From 01-Jan-1975 To 30-Oct-2026
  <button onclick="document.getElementById('dlg').remove(); window.__okClicked = true">Ok</button></div>"""


def test_availability_popup_is_read_and_dismissed(page):
    page.set_content(AVAILABILITY_POPUP)
    assert ec._read_availability_popup(page) == (date(1975, 1, 1), date(2026, 10, 30))
    assert page.evaluate("window.__okClicked") is True
    assert page.locator("#dlg").count() == 0


def test_availability_popup_absent_returns_none(page):
    page.set_content("<p>EC search form</p>")
    assert ec._read_availability_popup(page) is None


def test_clamp_to_availability():
    got = ec._clamp(date(1990, 1, 1), date(2026, 11, 4), (date(1975, 1, 1), date(2026, 10, 30)))
    assert got == (date(1990, 1, 1), date(2026, 10, 30))


RESULT_LINKS = """
<p>Click Here to know data availability period <a href="#" id="avail">Click Here</a></p>
<p style="display:none"><a href="#" id="hidden">Click Here</a></p>
<p>Your EC is ready. <a href="#" id="dl">Click Here</a> to download.</p>"""


def test_mark_result_link_skips_availability_and_hidden(page):
    page.set_content(RESULT_LINKS)
    assert page.evaluate(ec._MARK_RESULT_LINK_JS) is True
    assert page.locator("[data-ecdl]").count() == 1
    assert page.locator("[data-ecdl]").get_attribute("id") == "dl"


def test_mark_result_link_false_when_only_availability_link(page):
    page.set_content('<p>Click Here to know data availability period <a href="#">Click Here</a></p>')
    assert page.evaluate(ec._MARK_RESULT_LINK_JS) is False
    assert page.locator("[data-ecdl]").count() == 0


TOO_MANY_MODAL = """
<div id="MobileAppModal" class="modal" style="display:none">Mobile App</div>
<div class="modal" style="display:block; position:fixed; top:0; left:0; width:100%">
  <div class="modal-dialog"><div class="modal-content">
    <p>Number of Schedules for provided search criteria is more than 200.Please provide the email address and EC pdf will be sent on the same.</p>
    <button onclick="document.querySelectorAll('.modal')[1].style.display='none'; window.__ok=true">Ok</button>
  </div></div>
</div>"""


def test_poll_for_result_catches_too_many_schedules_modal(page):
    from services.ec_service.captcha.poll_for_result import _poll_for_result
    from services.ec_service.result.patterns import _POPUP_TEXT_JS, _TOO_MANY_RE

    page.set_content(TOO_MANY_MODAL)
    popups = page.evaluate(_POPUP_TEXT_JS)
    assert len(popups) >= 1 and _TOO_MANY_RE.search(popups[0])
    resp, found, _ = _poll_for_result(page, {}, [], lambda d: None, set())
    assert found is False
    assert resp["status"] == "too_many"
    assert "more than 200" in resp["message"]
    assert page.evaluate("window.__ok") is True


def test_read_availability_popup_handles_apply_from_notice(page):
    page.set_content(
        "<div id='d'>Please apply EC from 05-Nov-2022, since the digital data is available "
        "from that date only for the selected village <button onclick='window.__okFrom=true'>Ok</button></div>"
    )
    got = ec._read_availability_popup(page)
    assert got is not None and got[0] == date(2022, 11, 5)
    assert page.evaluate("window.__okFrom") is True


def test_grab_ec_pdf_accepts_download_listener(page):
    from services.ec_service.result.grab_ec_pdf import _grab_ec_pdf
    import tempfile, os

    page.set_content("<a id='dl' download='ec.pdf' href='data:application/pdf,%25PDF-1.4%0Atest'>Click Here</a>")
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "out.pdf")
        how = _grab_ec_pdf(page, page.context, page.locator("#dl"), out, wait_s=5)
        assert how == "download"
        assert open(out, "rb").read().startswith(b"%PDF")
