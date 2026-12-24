"""open_form: click an eservices entry link and find the #districtCode form."""
import re
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from core.errors import FetchError

from .constants import DISTRICT_SELECT, FORM_TIMEOUT_MS, MENU_IDS
from .save_debug import save_debug
from .swal import read_and_dismiss_swal

MAINT_RE = re.compile(r"under\s+emergency\s+maintenance|website\s+under\s+maintenance|temporarily\s+unavailable\s+due\s+to", re.I)
BACK_ONLINE_RE = re.compile(r"expected\s+to\s+be\s+back\s+online\s+by\s+([^.\n<]+)", re.I)
BOT_BLOCK_RE = re.compile(r"doesn['’]?t\s+allow\s+automated\s+browsers|protected\s+by\s+cap\b", re.I)


def _visible_page_text(page) -> str:
    texts = []
    for target in [page, *list(getattr(page, "frames", []) or [])]:
        try:
            t = (target.locator("body").inner_text(timeout=1500) or "").strip()
            if t:
                texts.append(t)
        except Exception:
            pass
    return "\n".join(texts)


def check_portal_bot_block(page, text: str | None = None) -> None:
    """Fail immediately when Cap blocks Playwright ('doesn't allow automated browsers')."""
    body = _visible_page_text(page) if text is None else text
    if body and BOT_BLOCK_RE.search(body):
        raise FetchError(
            "eservices.tn.gov.in blocks automated browsers (Protected by Cap). "
            "Open https://eservices.tn.gov.in/ in your normal browser, download the Patta PDF, and upload it here.",
            503,
        )


def check_portal_maintenance(page) -> None:
    """Fail immediately with HTTP 503 when eservices.tn.gov.in serves its maintenance notice or Cap block."""
    text = _visible_page_text(page)
    if not text:
        return
    check_portal_bot_block(page, text)
    if not MAINT_RE.search(text):
        return
    m = BACK_ONLINE_RE.search(text)
    back = f" (expected back by {m.group(1).strip()})" if m else ""
    raise FetchError(
        f"eservices.tn.gov.in is temporarily unavailable due to emergency maintenance{back}. Try again later.",
        503,
    )


def _dismiss_lang_modal(page) -> None:
    """Select English and close the CitizenServices welcome modal if visible."""
    try:
        page.evaluate(
            """() => {
                try { localStorage.setItem('siteLang', 'en'); } catch (_) {}
                const enBtn = document.getElementById('chooseEnglish')
                    || document.querySelector('#langWelcomeOverlay .lang-option-btn');
                if (enBtn) enBtn.click();
                const overlay = document.getElementById('langWelcomeOverlay');
                if (overlay) overlay.classList.add('hidden');
            }"""
        )
    except Exception:
        pass


def _open_new_portal_menu(page, menu_id: int) -> None:
    """Dismiss the CitizenServices language modal and invoke openMenu(id) until #districtCode attaches."""
    if page.locator(DISTRICT_SELECT).first.count():
        return
    deadline = time.time() + FORM_TIMEOUT_MS / 1000
    while True:
        check_portal_maintenance(page)
        try:
            if page.evaluate("() => typeof openMenu === 'function'"):
                break
        except Exception:
            pass
        if time.time() >= deadline:
            raise PlaywrightTimeoutError("Timed out waiting for openMenu")
        time.sleep(0.4)
    _dismiss_lang_modal(page)
    page.evaluate(f"openMenu({menu_id})")
    deadline = time.time() + FORM_TIMEOUT_MS / 1000
    while time.time() < deadline:
        try:
            if page.locator(DISTRICT_SELECT).first.count():
                page.locator(DISTRICT_SELECT).first.wait_for(state="attached", timeout=5000)
                return
            swal = read_and_dismiss_swal(page)
            if swal:
                raise FetchError(f"eservices.tn.gov.in: {swal}", 502)
        except FetchError:
            raise
        except Exception:
            pass
        time.sleep(0.4)
    raise PlaywrightTimeoutError(f"Timed out waiting for {DISTRICT_SELECT}")


def _find_entry(page, link_text: str):
    """Find the portal link/button matching link_text (exact or flexible A-Register/Patta/FMB/TSLR match)."""
    link = page.get_by_role("link", name=link_text).first
    if link.count():
        return link
    if "a-register" in link_text.lower():
        pat = re.compile(r"a[\s-]*register", re.I)
        for role in ("link", "button"):
            cand = page.get_by_role(role, name=pat).first
            if cand.count():
                return cand
    return link


def open_form(context, page, link_text: str, allow_frame: bool = False):
    """Open an eservices entry (new CitizenServices menu API or legacy link) and return the form page/frame."""
    check_portal_maintenance(page)
    menu_id = MENU_IDS.get(link_text)
    try:
        has_open_menu = bool(page.evaluate("() => typeof openMenu === 'function'"))
    except Exception:
        has_open_menu = False
    entry = _find_entry(page, link_text)
    if menu_id and (has_open_menu or "/login/" in (page.url or "") or not entry.count()):
        try:
            _open_new_portal_menu(page, menu_id)
            return page
        except FetchError:
            raise
        except PlaywrightTimeoutError:
            check_portal_maintenance(page)
            debug_path = save_debug(context.pages, "eservices_noform")
            print(f"[open_form] Form did not open for {link_text!r} ({menu_id}); debug={debug_path}")
            raise FetchError(
                f"eservices.tn.gov.in could not open '{link_text}' in time. Click Refresh to try again.",
                502,
            )

    link = entry
    try:
        link.wait_for(state="visible", timeout=FORM_TIMEOUT_MS)
    except PlaywrightTimeoutError:
        check_portal_maintenance(page)
        debug_path = save_debug(context.pages, "eservices_nolink")
        print(f"[open_form] Missing link {link_text!r}; debug={debug_path}")
        raise FetchError(
            f"eservices.tn.gov.in loaded without '{link_text}'. Click Refresh to try again.",
            502,
        )
    before = len(context.pages)
    link.click()
    deadline = time.time() + FORM_TIMEOUT_MS / 1000
    while time.time() < deadline:
        pages = list(context.pages)
        candidates = pages[before:][::-1] + [page]
        for p in candidates:
            try:
                loc = p.locator(DISTRICT_SELECT).first
                if loc.count():
                    loc.wait_for(state="attached", timeout=5000)
                    return p
                if allow_frame:
                    for fr in p.frames:
                        if fr is not p.main_frame and fr.locator(DISTRICT_SELECT).first.count():
                            return fr
            except Exception:
                continue
        time.sleep(0.5)
    debug_path = save_debug(context.pages, "eservices_noform")
    print(f"[open_form] Form did not open after clicking {link_text!r}; debug={debug_path}")
    raise FetchError(
        f"eservices.tn.gov.in did not open the form for '{link_text}' in time. Click Refresh to try again.",
        502,
    )
