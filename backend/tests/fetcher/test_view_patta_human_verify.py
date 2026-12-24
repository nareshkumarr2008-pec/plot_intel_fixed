from unittest.mock import patch

import _targets  # noqa: F401
import pytest
from playwright.sync_api import sync_playwright

from services import view_patta_service as vp


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context()
        pg = ctx.new_page()
        yield pg
        browser.close()


def test_inspect_human_verify_detects_cap_widget_states(page):
    page.set_content("<cap-widget><input type='checkbox' /> I'm a human</cap-widget>")
    assert vp._inspect_human_verify(page) == {"present": True, "verified": False}

    page.set_content("<cap-widget data-cap-solved='true'>Verified</cap-widget><input type='hidden' name='cap-token' value='tok123' />")
    assert vp._inspect_human_verify(page) == {"present": True, "verified": True}


def test_inspect_human_verify_absent_on_plain_form(page):
    page.set_content("<input id='surveyno' value='12' /><input id='mobileno' />")
    assert vp._inspect_human_verify(page) == {"present": False, "verified": False}


def test_pop_out_and_poll_hides_window_when_verified(page):
    page.set_content(
        "<cap-widget id='cw'>I'm a human</cap-widget>"
        "<input id='mobileno' style='display:block' />"
        "<button id='getotp'>Get OTP</button>"
    )
    state = {"page": page, "dialogs": [], "captured": {}}
    win_calls = []
    with patch.object(vp.eservices_shared, "set_window_state", side_effect=lambda p, s: win_calls.append(s) or True):
        res = vp._pop_out_for_human_verify(page, state, {"mobile_no": ""})
        assert res["status"] == "human_verify"
        assert win_calls == ["normal"]

        waiting = vp.poll(state, "sid-1")
        assert waiting["status"] == "waiting"

        # Simulate user completing 'I'm a human' in the popped-out browser
        page.evaluate("document.getElementById('cw').setAttribute('data-cap-solved', 'true')")
        done = vp.poll(state, "sid-1")
        assert done["status"] == "filled"
        assert win_calls == ["normal", "minimized"]


def test_check_portal_bot_block_raises_503(page):
    from core.errors import FetchError
    from services.eservices_shared.open_form import check_portal_bot_block

    page.set_content("<h1>eservices.tn.gov.in doesn't allow automated browsers.</h1><span>Protected by Cap</span>")
    with pytest.raises(FetchError) as exc:
        check_portal_bot_block(page)
    assert exc.value.status_code == 503
    assert "blocks automated browsers" in str(exc.value)
