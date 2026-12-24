import _targets  # noqa: F401
import pytest
from playwright.sync_api import sync_playwright

from services.tngis_service.plot_lookup import lookup, read_fmb, read_patta


def test_read_patta_captures_no_record_banner_immediately():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.set_content(
            "<div id='info'>"
            "  <button id='profile-tab'>Patta</button>"
            "  <div class='alert'>no record found or user is not allowed to view this land</div>"
            "</div>"
        )
        out = {}
        read_patta._read_patta(page, out)
        browser.close()
    assert out["patta_status"] == "not_found"
    assert "no record found or user is not allowed to view this land" in out["patta_error"]


def test_read_patta_and_fmb_capture_areg_alert_verbatim():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.set_content(
            "<div id='info'>"
            "  <button id='profile-tab'>Patta</button>"
            "  <button id='next-tab'>FMB</button>"
            "  <div class='alert alert-danger'>No sub divisions found in Areg for the selected location</div>"
            "</div>"
        )
        out_patta = {}
        read_patta._read_patta(page, out_patta)
        out_fmb = {}
        read_fmb._read_fmb(page, out_fmb)
        browser.close()
    assert out_patta["patta_error"] == "No sub divisions found in Areg for the selected location"
    assert out_fmb["fmb_error"] == "No sub divisions found in Areg for the selected location"


def test_lookup_classifies_land_details_without_attribute_error(monkeypatch):
    monkeypatch.setitem(lookup.S, "logged_in", True)
    monkeypatch.setattr(lookup, "_ensure_browser", lambda: object())
    monkeypatch.setattr(lookup, "_set_location", lambda page, lat, lon: None)
    monkeypatch.setattr(lookup, "_open_viewer", lambda page: None)
    monkeypatch.setattr(lookup, "_session_lost", lambda page: False)
    monkeypatch.setattr(lookup, "_close_popups", lambda page: None)
    monkeypatch.setattr(lookup, "_open_parcel", lambda page, lat, lon: "Survey Number: 100\nSub Division: 1\nULPIN: U1")

    def fake_read_patta(page, out, **kw):
        out["land_details_text"] = "Land Type: Nanjai\nPoramboke: -"
        out["land_details_rows"] = [["Land Type", "Nanjai"], ["Poramboke", "-"], ["Extent", "0 - 12.50"]]
        out["owners"] = [["Owner"], ["ச. குமார்"]]

    monkeypatch.setattr(lookup, "_read_patta", fake_read_patta)
    res = lookup.lookup({"survey_no": "100", "record_kind": "patta", "lat": 12.9, "lon": 80.0})
    assert res["status"] == "success"
    assert res["record_kind"] == "patta"
    assert isinstance(res["land"], dict)
