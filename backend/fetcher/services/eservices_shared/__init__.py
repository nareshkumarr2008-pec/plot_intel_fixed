"""Shared District -> Taluk -> Village hierarchy and form helpers for eservices.tn.gov.in tools.

Package split of the former eservices_shared.py: one function (or constants table) per file;
every old name is re-exported here.
"""
import json
import os
import re
import time

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.config import ESERVICES_IGNORE_TLS, PLAYWRIGHT_HEADLESS
from core.errors import FetchError

from .constants import (
    DATA_DIR, DEBUG_DIR, DIRECT_AJAX, DISTRICT_SELECT, ESERVICES_URL, FORM_TIMEOUT_MS, HIERARCHY_PATH,
    OPTIONS_TIMEOUT_MS, TALUK_SELECT, VILLAGE_CACHE_DIR, VILLAGE_SELECT,
)
from .rate_state import BLOCK_TYPES, RATE_LIMIT_MSG, _diag, _rate_hits
from .be_gentle import be_gentle
from .diag_summary import diag_summary
from .rate_limited import rate_limited
from .save_debug import save_debug
from .open_form import open_form
from .get_hierarchy import _hierarchy_cache, get_hierarchy
from .wait_for_cascade import _wait_for_cascade
from .village_cache_path import _village_cache_path
from .options import _options
from .wait_for_options import _COUNT_JS, wait_for_options
from .name_key import _name_key
from .browser import CHANNEL, launch_browser
from .otp_patterns import OTP_LIMIT_RE, OTP_OK_RE, TIMER_RE, _OTP_TEXT_JS
from .send_otp import send_otp
from .fill_survey_and_subdivision import fill_survey_and_subdivision
from .fill_location import fill_location
from .choose_option import choose_option
from .get_villages import get_villages
from .get_villages_browser import _get_villages_browser

__all__ = [
    "json", "os", "re", "time", "sync_playwright", "PlaywrightTimeoutError", "ESERVICES_IGNORE_TLS",
    "PLAYWRIGHT_HEADLESS", "FetchError", "DATA_DIR", "DEBUG_DIR", "DIRECT_AJAX", "DISTRICT_SELECT",
    "ESERVICES_URL", "FORM_TIMEOUT_MS", "HIERARCHY_PATH", "OPTIONS_TIMEOUT_MS", "TALUK_SELECT",
    "VILLAGE_CACHE_DIR", "VILLAGE_SELECT", "BLOCK_TYPES", "RATE_LIMIT_MSG", "_diag", "_rate_hits",
    "be_gentle", "diag_summary", "rate_limited", "save_debug", "open_form", "_hierarchy_cache",
    "get_hierarchy", "_wait_for_cascade", "_village_cache_path", "_options", "_COUNT_JS",
    "wait_for_options", "_name_key", "CHANNEL", "launch_browser", "OTP_LIMIT_RE", "OTP_OK_RE",
    "TIMER_RE", "_OTP_TEXT_JS", "send_otp", "fill_survey_and_subdivision", "fill_location",
    "choose_option", "get_villages", "_get_villages_browser",
]
