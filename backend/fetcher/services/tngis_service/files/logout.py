from ..config import VIEWER_URL
from ..state import S

_TNGIS_LOGOUT_JS = """async () => {
  const api = (typeof GI_API === 'string' && GI_API)
    || (typeof API_BASE_URL === 'string' && API_BASE_URL)
    || 'https://tngis.tn.gov.in/apps/gi_viewer_api/gi_mvc/api/v1';
  try {
    await fetch(`${api}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    });
  } catch {}
  try {
    document.cookie = 'tngis_user_info=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
    localStorage.clear();
    sessionStorage.clear();
  } catch {}
}"""


def logout():
    ctx = S.get("context")
    page = S.get("page")
    if page is not None:
        try:
            url = getattr(page, "url", "") or ""
            if "tngis.tn.gov.in" in url:
                page.evaluate(_TNGIS_LOGOUT_JS)
        except Exception:
            pass
    if ctx is not None:
        try:
            ctx.clear_cookies()
        except Exception:
            pass
    if page is not None:
        try:
            page.goto(VIEWER_URL, timeout=10000, wait_until="domcontentloaded")
        except Exception:
            pass
    S.update(
        logged_in=False,
        login_at=0.0,
        form_at=0.0,
        creds=None,
        map_mode=None,
        reloaded_once=False,
        capturing=False,
    )
    return {"status": "logged_out"}
