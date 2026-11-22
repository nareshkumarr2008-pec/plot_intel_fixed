import time

from ..result.page_answer import _page_answer
from ..result.page_lines import _page_lines
from ..result.patterns import (
    _MARK_RESULT_LINK_JS, _NIL_RE, _POPUP_TEXT_JS, _PORTAL_MSG_RE, _TOO_MANY_RE,
)
from ..result.read_availability_popup import _read_availability_popup
from .availability_retry_response import _availability_retry_response
from .dismiss_message import _dismiss_message
from .nil_answer_response import _nil_answer_response
from .page_nil_response import _page_nil_response
from .too_many_response import _too_many_response


def _poll_for_result(page, state: dict, alerts: list, on_dialog, before_lines: set):
    """Waits (up to 40s) for either the real result link or a message from the
    portal. Returns (early_response, found, messages): early_response is a
    finished response dict (nil / too_many / availability retry) or None."""
    found, messages = False, []
    deadline = time.time() + 40
    while time.time() < deadline:
        page.wait_for_timeout(700)
        if page.evaluate(_MARK_RESULT_LINK_JS):
            found = True
            break
        kind, text = _page_answer(page)
        if kind == "nil":
            return _nil_answer_response(page, text), found, messages
        if kind == "captcha":
            messages = [text]
            break
        too_many = [t for t in alerts + page.evaluate(_POPUP_TEXT_JS) if _TOO_MANY_RE.search(t)]
        if too_many:
            return _too_many_response(page, on_dialog, too_many[0]), found, messages
        avail = _read_availability_popup(page)
        if avail:
            s0, e0 = state.get("ec_dates") or avail
            if s0 >= avail[0] and e0 <= avail[1]:
                # Dates are already inside the range: the box was only
                # information and TNREGINET carries on with the search.
                continue
            return _availability_retry_response(page, state, on_dialog, avail, s0, e0), found, messages
        # Messages TNREGINET writes on the page itself (not in a popup).
        new_lines = [l for l in _page_lines(page) if l not in before_lines]
        nil = [l for l in new_lines if _NIL_RE.search(l)]
        if nil:
            return _page_nil_response(page, on_dialog, nil[0]), found, messages
        bad = [l for l in new_lines if _PORTAL_MSG_RE.search(l)]
        popup_texts = page.evaluate(_POPUP_TEXT_JS) + bad
        if alerts or popup_texts:
            messages = alerts + popup_texts
            if _dismiss_message(page):   # message was just "EC ready"
                found = True
            break
    return None, found, messages
