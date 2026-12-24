import pytest

from services.tngis_service import state
from services.tngis_service.browser import creds
from services.tngis_service.files import logout as tngis_logout, status_info
from services.tngis_service.login import captcha_image as cap_mod, start_login as start_mod
from services.tngis_service.viewer import map_ready as map_ready_mod


@pytest.fixture(autouse=True)
def _reset_tngis_state(monkeypatch):
    saved = {
        "logged_in": state.S.get("logged_in"),
        "login_at": state.S.get("login_at"),
        "form_at": state.S.get("form_at"),
        "creds": state.S.get("creds"),
        "page": state.S.get("page"),
    }
    state.S["logged_in"] = False
    state.S["login_at"] = 0.0
    state.S["form_at"] = 0.0
    state.S["creds"] = None
    state.S["page"] = None
    monkeypatch.delenv("GIS_MOBILE", raising=False)
    monkeypatch.delenv("GIS_PASSWORD", raising=False)
    yield
    state.S.update(saved)


def test_creds_accepts_explicit_credentials_without_env():
    assert creds._creds("9876543210", "secret") == ("9876543210", "secret")


def test_creds_rejects_invalid_mobile_without_env():
    with pytest.raises(Exception) as exc:
        creds._creds("12345", "secret")
    assert getattr(exc.value, "status", getattr(exc.value, "code", None)) == 400 or "10-digit" in str(exc.value)


def test_status_reports_configured_and_masked_mobile_hint(monkeypatch):
    monkeypatch.setenv("GIS_MOBILE", "9876543210")
    monkeypatch.setenv("GIS_PASSWORD", "secret")
    st = status_info._status()
    assert st["configured"] is True
    assert st["has_env_creds"] is True
    assert st["mobile_hint"] == "98••••••10"

    monkeypatch.delenv("GIS_MOBILE", raising=False)
    monkeypatch.delenv("GIS_PASSWORD", raising=False)
    st_no_env = status_info._status()
    assert st_no_env["configured"] is True
    assert st_no_env["has_env_creds"] is False
    assert st_no_env["mobile_hint"] == ""


def test_start_login_stores_session_creds_clears_stale_form_and_logout_resets(monkeypatch):
    class FakePage:
        def goto(self, *_a, **_kw):
            pass

        def wait_for_timeout(self, _ms):
            pass

    fake_page = FakePage()
    filled = []
    monkeypatch.setattr(start_mod, "_ensure_browser", lambda: fake_page)
    monkeypatch.setattr(start_mod, "_form_ready", lambda _p: False)
    monkeypatch.setattr(start_mod, "_fill_form", lambda p: filled.append(p))
    monkeypatch.setattr(start_mod, "_captcha_image", lambda _p: "ZmFrZQ==")
    monkeypatch.setattr(start_mod, "VIEWER_URL", "about:blank")

    state.S["form_at"] = 123.0
    state.S["creds"] = ("9999999999", "oldpass")

    res = start_mod.start_login("9876543210", "newpass")
    assert res == {"status": "captcha", "captcha_image_base64": "ZmFrZQ=="}
    assert state.S["creds"] == ("9876543210", "newpass")
    assert len(filled) == 1

    out = tngis_logout.logout()
    assert out == {"status": "logged_out"}
    assert state.S["creds"] is None
    assert state.S["logged_in"] is False
    assert state.S["form_at"] == 0.0


def test_logout_clears_browser_cookies_and_storage(monkeypatch):
    events = []

    class FakePage:
        url = "https://tngis.tn.gov.in/apps/gi_viewer/map-viewer/index.html"

        def evaluate(self, js):
            assert "/auth/logout" in js
            events.append("tngis_logout")

        def goto(self, url, **_kw):
            events.append(f"goto:{url}")

    class FakeCtx:
        def clear_cookies(self):
            events.append("cookies")

    monkeypatch.setattr(tngis_logout, "VIEWER_URL", "https://tngis.tn.gov.in/apps/gi_viewer/index.html")
    state.S["page"] = FakePage()
    state.S["context"] = FakeCtx()
    state.S["logged_in"] = True
    state.S["creds"] = ("9876543210", "pw")

    assert tngis_logout.logout() == {"status": "logged_out"}
    assert events == ["tngis_logout", "cookies", "goto:https://tngis.tn.gov.in/apps/gi_viewer/index.html"]
    assert state.S["logged_in"] is False
    assert state.S["creds"] is None


def test_captcha_image_refreshes_and_waits_when_first_draw_is_blank():
    calls = []

    class FakeLoc:
        def __init__(self, sel):
            self.sel = sel

        @property
        def first(self):
            return self

        def wait_for(self, **_kw):
            pass

        def count(self):
            return 1

        def is_visible(self):
            return True

        def click(self, **_kw):
            calls.append(f"click:{self.sel}")

        def screenshot(self, **_kw):
            calls.append(f"shot:{self.sel}")
            return b"cap-png"

    class FakePage:
        def get_by_placeholder(self, _pat):
            return FakeLoc("placeholder")

        def locator(self, sel):
            return FakeLoc(sel)

        def evaluate(self, _js):
            calls.append("find")
            return True

        def wait_for_function(self, _js, *, arg=None, timeout=None):
            calls.append(f"wait:{arg}:{timeout}")
            if calls.count(f"wait:{arg}:{timeout}") == 1:
                raise TimeoutError("still blank")

        def wait_for_timeout(self, _ms):
            calls.append("sleep")

    img = cap_mod._captcha_image(FakePage())
    assert img.startswith("data:image/png;base64,")
    assert "click:#publicRefreshCaptcha" in calls
    assert calls[-1] == "shot:[data-pc-captcha='1']"


def test_map_ready_allows_position_fixed_map_container():
    assert "st.position !== 'fixed'" in map_ready_mod._FIND_MAP_JS
