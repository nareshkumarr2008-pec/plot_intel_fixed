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


def test_tngis_capture_keeps_only_the_newest_files(monkeypatch):
    monkeypatch.setitem(S, "captured", {})

    class Resp:
        status, headers = 200, {"content-type": "image/png"}

        def __init__(self, n):
            self.url = f"https://tngis.tn.gov.in/tile/{n}.png"

        def body(self):
            return b"x" * (tngis_capture.MIN_BYTES + 1)

    for n in range(tngis_capture.MAX_CAPTURED + 15):
        tngis_capture._capture(Resp(n))
    assert len(S["captured"]) == tngis_capture.MAX_CAPTURED
    assert f"https://tngis.tn.gov.in/tile/{tngis_capture.MAX_CAPTURED + 14}.png" in S["captured"]
    assert "https://tngis.tn.gov.in/tile/0.png" not in S["captured"]
