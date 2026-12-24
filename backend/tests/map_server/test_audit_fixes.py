import _targets
import pytest


def test_parcel_label_handles_zero_and_missing_parent_numbers():
    app = _targets.load("map_app")
    assert app._parcel_label("0", "225") == "Subdiv 225"
    assert app._parcel_label("", "82") == "Subdiv 82"
    assert app._parcel_label(None, None) == "No survey #"
    assert app._parcel_label("0", "") == "No survey #"
    assert app._parcel_label("1", "117") == "1/117"
    assert app._parcel_label("138", "") == "138"


def test_villages_geo_reports_completeness_flags(monkeypatch):
    app = _targets.load("map_app")

    class FakeVillages:
        def __init__(self, n):
            self.n = n

        def in_bbox(self, _b):
            return [{"type": "Feature", "properties": {"code": str(i)}} for i in range(self.n)]

    class FakeReg:
        mode = "statewide"
        outlines = {"type": "FeatureCollection", "features": []}

        def codes_for_bbox(self, _b):
            return [f"D{i}" for i in range(10)]

        def villages(self, _c):
            return FakeVillages(1)

    monkeypatch.setattr(app, "REG", FakeReg())
    res = app.villages_geo([78, 11, 80, 13], 10.0)
    assert res["complete"] is False
    assert res["truncated"] is True


def test_open_ec_form_falls_back_to_chrome():
    from services.ec_service.form.open_ec_form import _launch_browser

    calls = []

    class FakeChromium:
        def launch(self, **kwargs):
            calls.append(kwargs.get("channel"))
            if kwargs.get("channel") is None:
                raise RuntimeError("Executable doesn't exist")
            return "CHROME_BROWSER"

    class FakePW:
        chromium = FakeChromium()

    assert _launch_browser(FakePW(), "tnreginet.gov.in") == "CHROME_BROWSER"
    assert calls == [None, "chrome"]
