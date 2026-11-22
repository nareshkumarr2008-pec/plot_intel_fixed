import os
import re

from core.errors import FetchError


def _creds():
    mob = os.environ.get("GIS_MOBILE", "").strip()
    pwd = os.environ.get("GIS_PASSWORD", "")
    if not (re.fullmatch(r"\d{10}", mob) and pwd):
        raise FetchError("Add your GI Viewer login to fetcher/.env: GIS_MOBILE=<10-digit mobile> and "
                         "GIS_PASSWORD=<password>, then restart the fetcher.", 400)
    return mob, pwd
