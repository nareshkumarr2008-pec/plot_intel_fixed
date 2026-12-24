from ..browser.creds import env_creds
from ..state import S


def _mask(mob: str) -> str:
    return f"{mob[:2]}••••••{mob[-2:]}" if len(mob) >= 4 else ""


def _status():
    saved = S.get("creds")
    emob, epwd = env_creds()
    active_mob = (saved[0] if saved else "") or emob
    return {
        "logged_in": bool(S["logged_in"]),
        "since": S["login_at"] or None,
        "configured": True,
        "has_env_creds": bool(emob and epwd),
        "mobile_hint": _mask(active_mob),
    }
