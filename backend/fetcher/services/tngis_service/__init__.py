"""Patta, FMB, ULPIN and guideline value from TNGIS "Tamil Nilam – GI Viewer" (tngis.tn.gov.in).

Uses YOUR GI Viewer account (Public login: mobile + password + captcha). PlotChoice drives the
viewer the way a person does – it clicks and reads what the page shows. It does NOT call the
viewer's API directly: those requests are encrypted by the viewer's own page, and recreating
that would mean getting around a protection TNGIS put there.

One login is kept open (its own browser, in one thread) for as long as TNGIS keeps the session,
so each plot after the first needs no captcha and no OTP.

Steps for a plot
  1. centre the viewer's map on the plot's centroid and click it -> "Land Parcel Information"
     (district / taluk / village, ULPIN, survey number, sub-division)
     fallback: the viewer's "Search by Survey" form
  2. Patta icon  -> Ownership Details (table), Land Details, Patta View (saved as an image)
  3. FMB icon    -> sketch (PDF/image response, or a screenshot of what is shown)
  4. G-Value icon-> guideline value text

Selectors are by visible text (labels seen in the viewer: "Existing User", "Public", "Mobile No",
"Password", "Enter captcha", "Login", "Land Parcel Information", "Patta", "Ownership Details",
"Land Details", "Patta View", "FMB", "G-Value"). Anything not found saves a debug screenshot in
fetcher/debug/ and says which step failed. Not yet run against the live viewer.
"""
# Every name the old single-file module exposed is re-exported here (underscore-private ones too),
# so `from services import tngis_service as T; T.<name>` keeps working. Submodules import their
# siblings directly (never from this file), so there are no import cycles.
import base64 as base64
import os as os
import re as re
import threading as threading
import time as time
from concurrent.futures import ThreadPoolExecutor as ThreadPoolExecutor

from playwright.sync_api import TimeoutError as PWTimeout, sync_playwright as sync_playwright

from core.config import PLAYWRIGHT_HEADLESS as PLAYWRIGHT_HEADLESS
from core.errors import FetchError as FetchError
from services import a_register_service as a_register_service, eservices_shared as eservices_shared

from .config import DOWNLOAD_DIR as DOWNLOAD_DIR, MAP_URL as MAP_URL, VIEWER_URL as VIEWER_URL
from .state import EXEC as EXEC, LOCK as LOCK, S as S

from .browser.capture import _capture as _capture
from .browser.click_text import _click_text as _click_text
from .browser.close import _close as _close
from .browser.creds import _creds as _creds
from .browser.debug import _debug as _debug
from .browser.ensure_browser import _MAP_HOOK as _MAP_HOOK, _ensure_browser as _ensure_browser
from .browser.wait_text import _wait_text as _wait_text

from .facilities.facility_rows import _FAC_ROW as _FAC_ROW, _facility_rows as _facility_rows
from .facilities.js import _FAC_LABELS_JS as _FAC_LABELS_JS, _FAC_TEXT_JS as _FAC_TEXT_JS
from .facilities.known_facilities import KNOWN_FACILITIES as KNOWN_FACILITIES
from .facilities.read_facilities import _read_facilities as _read_facilities

from .files.file_path import file_path as file_path
from .files.logout import logout as logout
from .files.save_view import _save_view as _save_view
from .files.status import status as status
from .files.status_info import _status as _status

from .login.captcha_image import _captcha_image as _captcha_image
from .login.js import _LOGGED_IN_JS as _LOGGED_IN_JS
from .login.login_form_open import _login_form_open as _login_form_open
from .login.new_captcha import new_captcha as new_captcha
from .login.safe_captcha import _safe_captcha as _safe_captcha
from .login.session_lost import _session_lost as _session_lost
from .login.start_login import start_login as start_login
from .login.submit_login import _SUBMIT_JS as _SUBMIT_JS, submit_login as submit_login
from .login.visible_message import _visible_message as _visible_message

from .parse.panel_text import _panel_text as _panel_text
from .parse.parse_info import _parse_info as _parse_info
from .parse.table_after import _table_after as _table_after
from .parse.visible_lines import _visible_lines as _visible_lines
from .parse.visible_table import _visible_table as _visible_table

from .plot_lookup.lookup import lookup as lookup
from .plot_lookup.open_parcel import _CENTRE_JS as _CENTRE_JS

from .viewer.close_popups import _close_popups as _close_popups
from .viewer.map_ready import _FIND_MAP_JS as _FIND_MAP_JS, _map_ready as _map_ready
from .viewer.my_location import _MAP_BOX_JS as _MAP_BOX_JS, _via_my_location as _via_my_location
from .viewer.open_viewer import _open_viewer as _open_viewer

__all__ = [
    "base64",
    "os",
    "re",
    "threading",
    "time",
    "ThreadPoolExecutor",
    "PWTimeout",
    "sync_playwright",
    "PLAYWRIGHT_HEADLESS",
    "FetchError",
    "a_register_service",
    "eservices_shared",
    "DOWNLOAD_DIR",
    "MAP_URL",
    "VIEWER_URL",
    "EXEC",
    "LOCK",
    "S",
    "_capture",
    "_click_text",
    "_close",
    "_creds",
    "_debug",
    "_MAP_HOOK",
    "_ensure_browser",
    "_wait_text",
    "_FAC_ROW",
    "_facility_rows",
    "_FAC_LABELS_JS",
    "_FAC_TEXT_JS",
    "KNOWN_FACILITIES",
    "_read_facilities",
    "file_path",
    "logout",
    "_save_view",
    "status",
    "_status",
    "_captcha_image",
    "_LOGGED_IN_JS",
    "_login_form_open",
    "new_captcha",
    "_safe_captcha",
    "_session_lost",
    "start_login",
    "_SUBMIT_JS",
    "submit_login",
    "_visible_message",
    "_panel_text",
    "_parse_info",
    "_table_after",
    "_visible_lines",
    "_visible_table",
    "lookup",
    "_CENTRE_JS",
    "_close_popups",
    "_FIND_MAP_JS",
    "_map_ready",
    "_MAP_BOX_JS",
    "_via_my_location",
    "_open_viewer",
]
