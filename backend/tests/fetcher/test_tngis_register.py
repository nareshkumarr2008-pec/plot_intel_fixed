import pytest

import _targets
from services.tngis_service import state
from services.tngis_service.login import register as reg_mod

bridge = _targets.load("bridge")


@pytest.fixture(autouse=True)
def _reset_state():
    saved = dict(state.S)
    state.S["logged_in"] = False
    state.S["creds"] = None
    state.S["dialogs"] = []
    yield
    state.S.clear()
    state.S.update(saved)


class _Loc:
    def __init__(self, page, selector):
        self.page = page
        self.selector = selector

    @property
    def first(self):
        return self

    def count(self):
        return 6 if ".otp-box input" in self.selector else 1

    def nth(self, _idx):
        return self

    def is_visible(self):
        return True

    def wait_for(self, **_kw):
        pass

    def click(self, **_kw):
        self.page.clicks.append(self.selector)
        if "#btnNextStep1" in self.selector:
            self.page.active_step = 2
        elif "#btnNextStep2" in self.selector:
            self.page.active_step = 3
        elif ".verify-btn" in self.selector:
            self.page.otp_open = True
        elif "#submitOtp" in self.selector:
            self.page.otp_open = False
            self.page.otp_verified = True
        elif "#btnComplete" in self.selector:
            self.page.active_step = 5

    def fill(self, value, **_kw):
        self.page.fills[self.selector] = value

    def select_option(self, value, **_kw):
        self.page.fills[self.selector] = value

    def check(self, **_kw):
        self.page.fills[self.selector] = True

    def dispatch_event(self, _ev):
        pass

    def input_value(self):
        return self.page.fills.get(self.selector, "")

    def inner_text(self):
        if "#otpLabel" in self.selector:
            return "Enter OTP sent to 9876543210"
        return ""

    def screenshot(self, **_kw):
        return b"png-bytes"


class _Page:
    def __init__(self):
        self.active_step = 1
        self.otp_open = False
        self.otp_verified = False
        self.clicks = []
        self.fills = {}

    def goto(self, *_a, **_kw):
        pass

    def wait_for_function(self, *_a, **_kw):
        pass

    def wait_for_timeout(self, _ms):
        pass

    def locator(self, selector):
        return _Loc(self, selector)

    def get_by_text(self, *_a, **_kw):
        return _Loc(self, "text")

    def evaluate(self, js, arg=None):
        if "step${step}Error" in js:
            return ""
        if "registerModal" in js and "getComputedStyle" in js:
            return True
        if "form-step[data-step" in js:
            return self.active_step == arg
        if "verify-status.active" in js:
            return self.otp_verified
        if "otpModal" in js:
            return self.otp_open
        return True


def test_bridge_allows_tngis_registration_routes():
    for endpoint in (
        "register/start",
        "register/captcha",
        "register/step1",
        "register/step2",
        "register/back",
        "register/send-otp",
        "register/verify-otp",
        "register/complete",
    ):
        assert bridge.rejection("POST", "tngis", endpoint) is None


def test_validation_rejects_bad_mobile_and_otp(monkeypatch):
    monkeypatch.setattr(reg_mod, "_ensure_browser", lambda: _Page())
    with pytest.raises(Exception) as exc1:
        reg_mod.send_register_otp("12345")
    assert "10-digit" in str(exc1.value)
    with pytest.raises(Exception) as exc2:
        reg_mod.verify_register_otp("12")
    assert "6-digit" in str(exc2.value)


def test_full_three_step_registration_flow(monkeypatch):
    page = _Page()
    monkeypatch.setattr(reg_mod, "_ensure_browser", lambda: page)
    monkeypatch.setattr(reg_mod, "VIEWER_URL", "about:blank")

    s0 = reg_mod.start_register()
    assert s0["status"] == "captcha" and s0["captcha_image_base64"].startswith("data:image/png;base64,")

    s1 = reg_mod.submit_register_step1({
        "title": "Mr",
        "full_name": "Test User",
        "dob": "1990-01-01",
        "relation_type": "S/O",
        "guardian_name": "Father Name",
        "gender": "male",
        "captcha_text": "ab12",
    })
    assert s1 == {"status": "step2"}

    s2 = reg_mod.submit_register_step2({
        "country": "India",
        "plot_door_no": "12A",
        "building_street": "Main St",
        "address_1": "Sirumathur",
    })
    assert s2 == {"status": "step3"}

    s_otp = reg_mod.send_register_otp("9876543210")
    assert s_otp["status"] == "otp_sent"

    v_otp = reg_mod.verify_register_otp("123456")
    assert v_otp == {"status": "verified"}

    done = reg_mod.complete_register({
        "mobile": "9876543210",
        "email": "test@example.com",
        "password": "Password@1",
    })
    assert done == {"status": "registered", "mobile": "9876543210"}
    assert state.S["creds"] == ("9876543210", "Password@1")
