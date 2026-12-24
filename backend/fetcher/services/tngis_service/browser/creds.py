import os
import re

from core.errors import FetchError

from ..state import S


def env_creds() -> tuple[str, str]:
    mob = os.environ.get("GIS_MOBILE", "").strip()
    pwd = os.environ.get("GIS_PASSWORD", "")
    return (mob, pwd) if (re.fullmatch(r"\d{10}", mob) and pwd) else ("", "")


def _creds(mobile: str = "", password: str = "") -> tuple[str, str]:
    mob = (mobile or "").strip()
    pwd = password or ""
    if mob or pwd:
        if not (re.fullmatch(r"\d{10}", mob) and pwd):
            raise FetchError("Enter a valid 10-digit TNGIS mobile number and password.", 400)
        return mob, pwd
    saved = S.get("creds")
    if saved and re.fullmatch(r"\d{10}", saved[0]) and saved[1]:
        return saved
    emob, epwd = env_creds()
    if emob and epwd:
        return emob, epwd
    raise FetchError("Sign in with your Tamil Nilam (TNGIS) mobile number and password.", 400)
