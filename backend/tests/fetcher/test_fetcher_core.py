"""Session routing, file paths, browser start-up and bounded per-session state."""
import asyncio

import _targets  # noqa: F401  (puts the fetcher on sys.path)
import pytest
from fastapi import HTTPException

from core import browser as core_browser
from core import http, session_store
from core.errors import FetchError
from services import fmb_service
from services.eservices_shared.be_gentle import be_gentle
from services.eservices_shared import rate_state
from services.tngis_service.browser import capture as tngis_capture
from services.tngis_service.state import S


def test_start_flow_maps_a_full_session_store_to_503(monkeypatch):
    monkeypatch.setattr(session_store, "_sessions", {f"s{i}": {} for i in range(session_store.MAX_SESSIONS)})
    monkeypatch.setattr(session_store, "cleanup_stale_sessions", lambda: None)
    with pytest.raises(HTTPException) as e:
        asyncio.run(http.start_flow(lambda state, params: {}, {}))
    assert e.value.status_code == 503


def test_start_flow_closes_the_session_when_the_first_step_fails():
    def boom(state, params):
        state["page"] = None
        raise FetchError("portal down", 502)

    before = set(session_store._sessions)
    with pytest.raises(HTTPException) as e:
        asyncio.run(http.start_flow(boom, {}))
    assert e.value.status_code == 502 and set(session_store._sessions) == before


def test_run_step_on_an_unknown_session_is_404():
    with pytest.raises(HTTPException) as e:
        asyncio.run(http.run_step("no-such-session", lambda state: {}))
    assert e.value.status_code == 404


def test_file_response_for_a_missing_file_is_404(tmp_path):
    with pytest.raises(HTTPException) as e:
        http.file_response(str(tmp_path / "gone.pdf"))
    assert e.value.status_code == 404
    with pytest.raises(HTTPException):
        http.file_response("")


def test_fmb_file_name_is_safe_for_slashes_and_spaces():
    name = fmb_service.result_filename({"district": "Pudukkottai", "taluk": "Illupur",
                                        "village": "Vilathu patti", "survey_no": "148/1"})
    assert name == "FMB_Pudukkottai_Illupur_Vilathu_patti_148_1.pdf"
    assert fmb_service.result_path(name).endswith(name)


@pytest.mark.parametrize("name", ["..", "..\\..\\secret.txt", "a/b.pdf", "", ".env"])
def test_fmb_result_path_rejects_traversal(name):
    assert fmb_service.result_path(name) == ""


def test_open_session_browser_keeps_what_started_so_it_can_be_closed(monkeypatch):
    class FakePlaywright:
        stopped = False

        def stop(self):
            self.stopped = True

    class FakeBrowser:
        def new_context(self, **kw):
            raise RuntimeError("no context")

    monkeypatch.setattr(core_browser, "sync_playwright", lambda: type("P", (), {"start": lambda self: FakePlaywright()})())
    state = {}
    with pytest.raises(FetchError) as e:
        core_browser.open_session_browser(state, lambda pw: FakeBrowser())
    assert e.value.status_code == 500
    assert isinstance(state["playwright"], FakePlaywright) and isinstance(state["browser"], FakeBrowser)


class FakeContext:
    def __init__(self):
        self.handlers, self.pages = {}, []

    def on(self, event, fn):
        self.handlers.setdefault(event, []).append(fn)

    def emit(self, event, arg=None):
        for fn in self.handlers.get(event, []):
            fn(arg)


def test_be_gentle_forgets_a_context_when_it_closes():
    ctx = FakeContext()
    be_gentle(ctx)
    ctx.emit("response", type("R", (), {"status": 429, "url": "https://eservices.tn.gov.in/x"})())
    assert rate_state._rate_hits[id(ctx)] == 1 and rate_state._diag[id(ctx)]
    ctx.emit("close", ctx)
    assert id(ctx) not in rate_state._rate_hits and id(ctx) not in rate_state._diag


class TngisResp:
    status = 200

    def __init__(self, url, ct="image/png", size=None, length=None):
        self.url, self.read = url, 0
        self.headers = {"content-type": ct, **({"content-length": str(length)} if length is not None else {})}
        self._size = tngis_capture.MIN_BYTES + 1 if size is None else size

    def body(self):
        self.read += 1
        return b"x" * self._size


def test_tngis_capture_keeps_only_the_newest_files(monkeypatch):
    monkeypatch.setitem(S, "captured", {})
    monkeypatch.setitem(S, "capturing", True)
    for n in range(tngis_capture.MAX_CAPTURED + 15):
        tngis_capture._capture(TngisResp(f"https://tngis.tn.gov.in/doc/{n}.png"))
    assert len(S["captured"]) == tngis_capture.MAX_CAPTURED
    assert f"https://tngis.tn.gov.in/doc/{tngis_capture.MAX_CAPTURED + 14}.png" in S["captured"]
    assert "https://tngis.tn.gov.in/doc/0.png" not in S["captured"]


def test_tngis_capture_reads_nothing_unless_a_step_is_waiting_for_a_file(monkeypatch):
    monkeypatch.setitem(S, "captured", {})
    monkeypatch.setitem(S, "capturing", False)
    r = TngisResp("https://tngis.tn.gov.in/doc/fmb.pdf", "application/pdf")
    tngis_capture._capture(r)
    assert r.read == 0 and S["captured"] == {}
    tngis_capture.capture_on()
    tngis_capture._capture(r)
    assert list(S["captured"]) == ["https://tngis.tn.gov.in/doc/fmb.pdf"]
    tngis_capture.capture_off()
    assert S["capturing"] is False


@pytest.mark.parametrize("url", [
    "https://tngis.tn.gov.in/tiles/basemap/12/2950/1870.png",
    "https://tile.example.org/15/23456/15432.jpg",
    "https://tngis.tn.gov.in/geoserver/gwc/service/wmts?SERVICE=WMTS&REQUEST=GetTile&LAYER=x",
    "https://tngis.tn.gov.in/captcha/image.png",
    "https://mt1.google.com/vt/lyrs=s&x=10&y=20&z=19",
    "https://tngis.tn.gov.in/apps/gi_viewer/assets/logo/tn-logo.png",
])
def test_tngis_capture_skips_map_tiles_and_the_captcha(monkeypatch, url):
    monkeypatch.setitem(S, "captured", {})
    monkeypatch.setitem(S, "capturing", True)
    r = TngisResp(url)
    tngis_capture._capture(r)
    assert r.read == 0 and S["captured"] == {}


def test_tngis_save_view_prefers_pdf_over_image(monkeypatch, tmp_path):
    from services.tngis_service.files import save_view

    monkeypatch.setattr(save_view, "DOWNLOAD_DIR", str(tmp_path))
    monkeypatch.setitem(S, "captured", {
        "https://tngis.tn.gov.in/doc/patta.pdf": ("application/pdf", b"%PDF-1.4 ok", 1.0),
        "https://tngis.tn.gov.in/other/overlay.png": ("image/png", b"PNG" * 2000, 9.0),
    })
    res = save_view._save_view(None, "patta")
    assert res["from"] == "download" and res["type"] == "application/pdf" and res["file"].endswith(".pdf")
    assert (tmp_path / res["file"]).read_bytes() == b"%PDF-1.4 ok"


def test_tngis_capture_skips_small_files_by_their_header(monkeypatch):
    monkeypatch.setitem(S, "captured", {})
    monkeypatch.setitem(S, "capturing", True)
    r = TngisResp("https://tngis.tn.gov.in/icons/pin.png", length=800)
    tngis_capture._capture(r)
    assert r.read == 0 and S["captured"] == {}


def test_tngis_notes_the_viewers_login_answer(monkeypatch):
    monkeypatch.setitem(S, "login_resp", None)
    monkeypatch.setitem(S, "capturing", False)
    r = TngisResp("https://tngis.tn.gov.in/api/user/login", "application/json")
    r.request = type("Q", (), {"method": "POST"})()
    tngis_capture._capture(r)
    assert S["login_resp"][0] == 200
    r.request.method = "GET"
    monkeypatch.setitem(S, "login_resp", None)
    tngis_capture._capture(r)
    assert S["login_resp"] is None


def test_tngis_login_confirmation():
    from services.tngis_service.login.submit_login import GONE_POLLS, login_confirmed

    form = {"cap": True, "pass": False, "out": False}
    gone = {"cap": False, "pass": False, "out": False}
    assert not login_confirmed(form, 0, (200, 10.0), 5.0)                  # form still showing
    assert login_confirmed(gone, 1, (200, 10.0), 5.0)                      # login request answered: at once
    assert not login_confirmed(gone, 1, (200, 1.0), 5.0)                   # an answer from before this submit
    assert not login_confirmed(gone, 1, (401, 10.0), 5.0)
    assert login_confirmed(gone, GONE_POLLS, None, 5.0)                    # form stayed gone long enough
    assert login_confirmed({**gone, "out": True}, 1, None, 5.0)            # logout link showing


def test_tngis_map_wait_follows_what_worked_last_time():
    from services.tngis_service.config import MAP_WAIT_S
    from services.tngis_service.viewer.open_viewer import KNOWN_MAP_WAIT_S, map_wait_s

    assert map_wait_s(None) == MAP_WAIT_S
    assert map_wait_s("map") == KNOWN_MAP_WAIT_S
    assert map_wait_s("locate") == 0


def test_tngis_warm_up_is_off_under_pytest(monkeypatch):
    from services.tngis_service.login.warm_up import warm_up, warm_up_wanted

    monkeypatch.setenv("GIS_MOBILE", "9876543210")
    monkeypatch.setenv("GIS_PASSWORD", "x")
    assert warm_up_wanted() is False
    assert warm_up() == {"status": "skipped"}


def test_goto_with_retry_recovers_from_transient_dns_error(monkeypatch):
    monkeypatch.setattr(core_browser.time, "sleep", lambda _s: None)
    calls = []

    class FakePage:
        def goto(self, url, timeout=60000):
            calls.append((url, timeout))
            if len(calls) < 2:
                raise RuntimeError("Page.goto: net::ERR_NAME_NOT_RESOLVED at https://eservices.tn.gov.in/")
            return "ok"

    assert core_browser.goto_with_retry(FakePage(), "https://eservices.tn.gov.in/", attempts=3) == "ok"
    assert len(calls) == 2


def test_goto_with_retry_does_not_retry_non_transient_errors(monkeypatch):
    monkeypatch.setattr(core_browser.time, "sleep", lambda _s: None)
    calls = []

    class FakePage:
        def goto(self, url, timeout=60000):
            calls.append(url)
            raise RuntimeError("Page.goto: net::ERR_HTTP_RESPONSE_CODE_FAILURE")

    with pytest.raises(RuntimeError, match="ERR_HTTP_RESPONSE_CODE_FAILURE"):
        core_browser.goto_with_retry(FakePage(), "https://eservices.tn.gov.in/", attempts=3)
    assert len(calls) == 1


def test_chromium_launch_args_uses_nat64_when_ipv4_is_unreachable(monkeypatch):
    core_browser._HOST_RULE_CACHE.clear()
    monkeypatch.setattr(core_browser.socket, "getaddrinfo", lambda host, port, *a, **kw: [
        (core_browser.socket.AF_INET, core_browser.socket.SOCK_STREAM, 0, "", ("103.59.65.24", port)),
    ] if host == "tnreginet.gov.in" else [])
    monkeypatch.setattr(
        core_browser,
        "_can_connect",
        lambda addr, fam, port=443, timeout=1.5: fam == core_browser.socket.AF_INET6 and addr == "64:ff9b::673b:4118",
    )
    args = core_browser.chromium_launch_args("tnreginet.gov.in")
    assert "--disable-features=AsyncDns" in args
    assert "--host-resolver-rules=MAP tnreginet.gov.in [64:ff9b::673b:4118]" in args


def test_chromium_launch_args_skips_nat64_when_ipv4_works(monkeypatch):
    core_browser._HOST_RULE_CACHE.clear()
    monkeypatch.setattr(core_browser.socket, "getaddrinfo", lambda host, port, *a, **kw: [
        (core_browser.socket.AF_INET, core_browser.socket.SOCK_STREAM, 0, "", ("103.59.65.24", port)),
    ])
    monkeypatch.setattr(core_browser, "_can_connect", lambda addr, fam, port=443, timeout=1.5: fam == core_browser.socket.AF_INET)
    assert core_browser.chromium_launch_args("tnreginet.gov.in") == ["--disable-features=AsyncDns"]


def test_ec_patterns_and_stuck_response_messages():
    from services.ec_service.captcha.stuck_response import _ui_message
    from services.ec_service.result.patterns import _BAD_CAPTCHA_RE, _NIL_RE, _PORTAL_MSG_RE

    assert _BAD_CAPTCHA_RE.search("Captcha does not match")
    assert _NIL_RE.search("No transactions found for the given period")
    assert _PORTAL_MSG_RE.search("Survey number should be numeric")
    assert "new captcha" in _ui_message("no message", False, True).lower()
    assert _ui_message("no message", False, False) == "TNREGINET did not return a result. Please try again."


def test_dialog_recorder_ignores_benign_landtype_debug_alert():
    from services.eservices_shared.form_session import dialog_recorder

    seen = []
    dismissed = []
    on_dialog = dialog_recorder(seen, "a-register")

    class FakeDialog:
        def __init__(self, msg):
            self.message = msg

        def dismiss(self):
            dismissed.append(self.message)

    on_dialog(FakeDialog("landtype== R"))
    on_dialog(FakeDialog("Invalid Captcha"))
    assert seen == ["Invalid Captcha"] and dismissed == ["landtype== R", "Invalid Captcha"]


def test_tslr_read_options_filters_portal_undefined_placeholders():
    from services import tslr_selenium_service as tslr_sel

    class FakeOpt:
        def __init__(self, value, text):
            self._value, self.text = value, text

        def get_attribute(self, name):
            return self._value if name == "value" else None

    class FakeSelect:
        def find_elements(self, _by, _tag):
            return [FakeOpt("0", "-- Select --"), FakeOpt("undefined", "undefined"), FakeOpt("12", "Block 12")]

    class FakeDriver:
        def find_element(self, _by, _sel):
            return FakeSelect()

    assert tslr_sel._read_options(FakeDriver(), "#blockno") == [{"value": "12", "label": "Block 12"}]
    assert len(tslr_sel._read_options(FakeDriver(), "#blockno", include_invalid=True)) == 2
