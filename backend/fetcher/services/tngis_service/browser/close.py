from ..state import S


def _close():
    for k in ("page", "context", "browser"):
        try:
            if S.get(k):
                S[k].close()
        except Exception:
            pass
        S[k] = None
    try:
        if S.get("pw"):
            S["pw"].stop()
    except Exception:
        pass
    S.update(pw=None, logged_in=False, map_mode=None, reloaded_once=False)
