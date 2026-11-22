"""TNGIS service: URLs and the download folder."""
import os


VIEWER_URL = os.environ.get("TNGIS_URL", "https://tngis.tn.gov.in/apps/gi_viewer/index.html")
MAP_URL = os.environ.get("TNGIS_MAP_URL", "https://tngis.tn.gov.in/apps/gi_viewer/map-viewer/index.html")   # seen after login
# the old module sat in services/; this file sits in services/tngis_service/ -> one more dirname
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "downloads", "tngis")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
