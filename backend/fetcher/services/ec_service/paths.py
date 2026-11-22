"""Filesystem locations used by the EC service.

The old single-file module computed these from ``services/ec_service.py`` as
``dirname(dirname(__file__))`` (= the ``fetcher`` directory). This file lives
two levels deeper, so the base is computed once here and every path resolves to
exactly the same absolute location as before.
"""
import os

# services/ec_service/paths.py -> services/ec_service -> services -> fetcher
_FETCHER_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))

DOWNLOAD_DIR = os.path.join(_FETCHER_DIR, "downloads", "ec")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

DEBUG_DIR = os.path.join(_FETCHER_DIR, "debug")
os.makedirs(DEBUG_DIR, exist_ok=True)

# Zone -> District -> SRO tree, harvested once from the live English-locale
# form via scripts/harvest_ec_codes.py (real codes + labels, not hand-typed
# guesses like the old POC's ec_data.js). Refresh by re-running that script
# whenever TNREGINET's own hierarchy changes (rare - administrative
# boundaries, not something that needs live polling).
HIERARCHY_PATH = os.path.join(_FETCHER_DIR, "data", "ec_tn_hierarchy.json")

# Villages are NOT pre-harvested (tens of thousands statewide) - fetched
# lazily per-SRO on first request and cached here indefinitely.
VILLAGE_CACHE_DIR = os.path.join(_FETCHER_DIR, "data", "ec_villages_cache")
os.makedirs(VILLAGE_CACHE_DIR, exist_ok=True)

# Document Number mode's flat, statewide SRO list - harvested once via
# scripts/harvest_ec_document_sros.py (638 offices, refresh only if
# TNREGINET's own SRO list changes).
DOCUMENT_SRO_PATH = os.path.join(_FETCHER_DIR, "data", "ec_document_sros.json")
