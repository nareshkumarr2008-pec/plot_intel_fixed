import os
import re

from ..config import DOWNLOAD_DIR


def file_path(name):
    if not name or ".." in name or not re.fullmatch(r"[A-Za-z0-9_][\w.\-]{0,79}", name):
        return ""
    return os.path.join(DOWNLOAD_DIR, name)
