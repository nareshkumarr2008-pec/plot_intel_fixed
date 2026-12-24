"""Pre-populate backend/fetcher/data/ec_villages_cache/ for all active SROs in ec_tn_hierarchy.json.

Usage:
  python scripts/build_ec_village_cache.py              # all missing active SROs (~5-8 min)
  python scripts/build_ec_village_cache.py --zone 5     # only one zone (e.g. 5 = Salem)
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FETCHER = os.path.dirname(HERE)
if FETCHER not in sys.path:
    sys.path.insert(0, FETCHER)

from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from core.browser import chromium_launch_args
from services.ec_service.form.wait_not_busy import _wait_not_busy
from services.ec_service.hierarchy.get_hierarchy import get_hierarchy
from services.ec_service.hierarchy.village_cache_path import _village_cache_path
from services.ec_service.paths import VILLAGE_CACHE_DIR
from services.ec_service.portal.config import TNREGINET_ORIGIN
from services.ec_service.portal.open_portal import _open_portal
from services.ec_service.portal_selectors import (
    DISTRICT_SELECT, EC_LINK_TEXT, SRO_SELECT, VILLAGE_SELECT, ZONE_SELECT,
)
from services.eservices_shared.options import _options


def _open_ec_combos(page):
    _open_portal(page, "cache_villages")
    try:
        page.locator("#MobileAppModal").get_by_text("×").click(timeout=3000)
    except PlaywrightTimeoutError:
        pass
    page.locator("a").filter(has_text=EC_LINK_TEXT).click()
    page.locator(ZONE_SELECT).wait_for(state="visible", timeout=20000)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zone", default="", help="Only fetch this zone code")
    ap.add_argument("--district", default="", help="Only fetch this district code")
    args = ap.parse_args()

    os.makedirs(VILLAGE_CACHE_DIR, exist_ok=True)
    h = get_hierarchy()
    todo = []
    for zc, z in h.items():
        if args.zone and zc != args.zone:
            continue
        for dc, d in z.get("districts", {}).items():
            if args.district and dc != args.district:
                continue
            for sc, s in d.get("sros", {}).items():
                if sc.endswith(":0") or "closed" in (s.get("label") or "").lower():
                    continue
                path = _village_cache_path(zc, dc, sc)
                if not os.path.exists(path):
                    todo.append((zc, z["label"], dc, d["label"], sc, s["label"], path))

    print(f"Pending active SROs: {len(todo)}", flush=True)
    if not todo:
        return

    ok, failed = 0, 0
    t_start = time.time()
    with sync_playwright() as pw:
        host = urlparse(TNREGINET_ORIGIN).hostname or "tnreginet.gov.in"
        launch_args = chromium_launch_args(host)
        try:
            browser = pw.chromium.launch(headless=True, args=launch_args)
        except Exception:
            browser = pw.chromium.launch(channel="chrome", headless=True, args=launch_args)
        page = browser.new_page()
        _open_ec_combos(page)
        cur_z, cur_d = None, None
        for i, (zc, zl, dc, dl, sc, sl, path) in enumerate(todo, 1):
            try:
                if zc != cur_z:
                    _wait_not_busy(page)
                    page.locator(f'{ZONE_SELECT} option[value="{zc}"]').wait_for(state="attached", timeout=15000)
                    page.locator(ZONE_SELECT).select_option(zc)
                    _wait_not_busy(page)
                    page.locator(f'{DISTRICT_SELECT} option[value="{dc}"]').wait_for(state="attached", timeout=15000)
                    cur_z, cur_d = zc, None
                if dc != cur_d:
                    _wait_not_busy(page)
                    page.locator(f'{DISTRICT_SELECT} option[value="{dc}"]').wait_for(state="attached", timeout=15000)
                    page.locator(DISTRICT_SELECT).select_option(dc)
                    _wait_not_busy(page)
                    page.locator(f'{SRO_SELECT} option[value="{sc}"]').wait_for(state="attached", timeout=15000)
                    cur_d = dc
                _wait_not_busy(page)
                page.locator(f'{SRO_SELECT} option[value="{sc}"]').wait_for(state="attached", timeout=10000)
                page.locator(SRO_SELECT).select_option(sc)
                _wait_not_busy(page)
                page.locator(f"{VILLAGE_SELECT} option").nth(1).wait_for(state="attached", timeout=15000)
                villages = [{"value": v, "label": t} for v, t in _options(page.locator(VILLAGE_SELECT))
                            if v and v != "-1" and "select" not in t.lower()]
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(villages, f, ensure_ascii=False)
                ok += 1
                if i % 25 == 0 or i == len(todo):
                    print(f"[{i}/{len(todo)}] cached {ok} (last: {zl}/{dl}/{sl} -> {len(villages)} villages, {time.time()-t_start:.0f}s)", flush=True)
            except Exception as e:
                failed += 1
                print(f"[{i}/{len(todo)}] FAILED {zl}/{dl}/{sl} ({sc}): {e}", flush=True)
                try:
                    page.close()
                except Exception:
                    pass
                page = browser.new_page()
                _open_ec_combos(page)
                cur_z, cur_d = None, None
        browser.close()
    print(f"Done in {time.time()-t_start:.0f}s: cached {ok}, failed {failed}", flush=True)


if __name__ == "__main__":
    main()
