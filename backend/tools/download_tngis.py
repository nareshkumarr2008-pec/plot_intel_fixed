"""Download the TNGIS vector layers (tngis.tn.gov.in -> Downloads -> GIS Data) as shapefile zips.

  python tools/download_tngis.py                 # every layer the Downloads page lists
  python tools/download_tngis.py --list          # print the list only
  python tools/download_tngis.py Schools River   # only these layers (names as listed)
  python tools/download_tngis.py --skip-landuse  # leave out the three Landuse_* maps (1.1 GB)

Files go to downloads/tngis/<Layer>.zip, with downloads/tngis/manifest.json (layer name, TNGIS
layer id, size, the server's Last-Modified date). A layer is skipped when the local zip already has
the size the server reports, so re-running only fetches new or changed files.

The number in each download link is the layer id the TNGIS Generic API uses (e.g. 1472).
Terms of use: TNGIS data is for information only and not for commercial use without TNeGA's
approval. Get that approval before these layers are shown to customers.
"""
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(HERE, "downloads", "tngis")
LIST_URL = "https://tngis.tn.gov.in/tngis_api/api/api_results.php"
PAGE = 20
UA = {"User-Agent": "Mozilla/5.0 PlotChoice"}


def _ssl_context():
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        return ssl.create_default_context()


CTX = _ssl_context()


def _retry(fn, *args, tries=4):
    for attempt in range(1, tries + 1):
        try:
            return fn(*args)
        except Exception:
            if attempt == tries:
                raise
            time.sleep(10 * attempt)


def _post_once(url, data):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        rows = json.loads(r.read().decode("utf-8"))
    if not rows:
        raise ValueError("empty page")
    return rows


def _post(url, data):
    return _retry(_post_once, url, data)


def list_layers():
    """Every layer on the Downloads page: name, layer id, shapefile URL, KML URL."""
    layers, offset, total = [], 0, None
    while total is None or offset < total:
        rows = _post(LIST_URL, {"downloadVector_offset": offset, "query": "", "case": "getdownloadData"})
        for r in rows:
            html = r.get("vector files", "").replace("\\/", "/")
            lid = re.search(r"check_download_auth\((\d+)", html)
            shp = re.search(r'href="([^"]+\.zip)"', html)
            kml = re.search(r'href="([^"]+\.km[lz])"', html)
            layers.append({"name": r["layers"], "layer_id": int(lid.group(1)) if lid else None,
                           "shapefile_url": shp.group(1) if shp else None, "kml_url": kml.group(1) if kml else None})
        if total is None:
            total = int(rows[0]["vectorCount"])
        offset += PAGE
        time.sleep(0.5)
    return layers


def _head(url):
    req = urllib.request.Request(url, method="HEAD", headers=UA)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return int(r.headers.get("Content-Length") or 0), r.headers.get("Last-Modified")


def _download(url, dest):
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=600, context=CTX) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dest)


def main(argv):
    layers = list_layers()
    if "--list" in argv:
        for l in layers:
            print(f"{l['layer_id']:>5}  {l['name']}")
        print(f"{len(layers)} layers")
        return 0
    wanted = {a for a in argv if not a.startswith("--")}
    if wanted:
        layers = [l for l in layers if l["name"] in wanted]
    if "--skip-landuse" in argv:
        layers = [l for l in layers if not l["name"].startswith("Landuse_")]
    os.makedirs(OUT_DIR, exist_ok=True)
    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        manifest = {m["name"]: m for m in json.load(open(manifest_path, encoding="utf-8"))}
    failed = []
    for i, l in enumerate(layers, 1):
        if not l["shapefile_url"]:
            failed.append((l["name"], "no shapefile link"))
            continue
        dest = os.path.join(OUT_DIR, l["name"] + ".zip")
        try:
            size, modified = _retry(_head, l["shapefile_url"])
            if os.path.exists(dest) and os.path.getsize(dest) == size:
                print(f"[{i}/{len(layers)}] {l['name']}: up to date")
            else:
                print(f"[{i}/{len(layers)}] {l['name']}: downloading {size / 1e6:.1f} MB", flush=True)
                _retry(_download, l["shapefile_url"], dest)
            manifest[l["name"]] = {**l, "size": os.path.getsize(dest), "last_modified": modified,
                                   "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(sorted(manifest.values(), key=lambda m: m["name"]), f, indent=1)
        except Exception as e:
            print(f"[{i}/{len(layers)}] {l['name']}: FAILED {e}", flush=True)
            failed.append((l["name"], str(e)))
        time.sleep(0.5)
    print(f"\nDone: {len(layers) - len(failed)} of {len(layers)} layers in {OUT_DIR}")
    for name, err in failed:
        print(f"  failed: {name}: {err}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
