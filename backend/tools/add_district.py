"""Add (or choose) Tamil Nadu districts for the map – one command, Windows-friendly.

  python tools/add_district.py --list                      # show all 38 districts
  python tools/add_district.py Coimbatore Madurai          # ADD these to what's loaded
  python tools/add_district.py --only Chennai              # load ONLY these
  python tools/add_district.py 569 578                     # LGD district codes work too

First run downloads ~850 MB once into the downloads/ folder (re-used next time):
  - TNGIS cadastral snapshot   (DataMeet / ramSeraph indian_cadastrals, ~740 MB)
  - LGD village directory      (planemad/india-local-government-directory, ~10 MB)
  - National highway lines     (datta07/INDIAN-SHAPEFILES, ~100 MB)
Then rebuilds data/ (parcels, village outlines, names, highways). Restart server.py after.
Each district is ~100-250k parcels; a laptop handles about 3-5 districts in memory.
"""
import argparse, csv, difflib, io, json, os, subprocess, sys, time, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DL = os.path.join(ROOT, "downloads")
SOURCES = {
    "parcels": ("https://github.com/ramSeraph/indian_cadastrals/releases/download/tamil-nadu/TNGIS_TN_Cadastrals.parquet",
                "TNGIS_TN_Cadastrals.parquet"),
    "lgd": ("https://raw.githubusercontent.com/planemad/india-local-government-directory/master/village-directory.csv.zip",
            "village-directory.csv.zip"),
    "highways": ("https://raw.githubusercontent.com/datta07/INDIAN-SHAPEFILES/master/INDIA/INDIA_NATIONAL_HIGHWAY.geojson",
                 "INDIA_NATIONAL_HIGHWAY.geojson"),
}
COLUMNS = ["lgd_district_code", "lgd_taluk_code", "lgd_village_code",
           "district_code", "taluk_code", "village_code",   # TN revenue codes = eservices.tn.gov.in dropdown values
           "survey_number", "sub_division", "is_fmb", "geometry"]
WARN_PARCELS = 700_000  # ~3 MB of server RAM per 1,000 parcels


def download(key):
    url, name = SOURCES[key]
    os.makedirs(DL, exist_ok=True)
    path = os.path.join(DL, name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    tmp = path + ".part"
    print(f"Downloading {name} …")
    req = urllib.request.Request(url, headers={"User-Agent": "plotchoice-demo"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, last = 0, 0.0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if time.time() - last > 1:
                pct = f"{100 * done / total:5.1f}%" if total else ""
                print(f"\r  {done / 1e6:7.1f} MB {pct}", end="", flush=True)
                last = time.time()
    os.replace(tmp, path)
    print(f"\r  {done / 1e6:7.1f} MB done        ")
    return path


def lgd_csv():
    out = os.path.join(DL, "village-directory.csv")
    if not os.path.exists(out):
        with zipfile.ZipFile(download("lgd")) as z:
            member = next(n for n in z.namelist() if n.endswith(".csv"))
            with z.open(member) as src, open(out, "wb") as dst:
                dst.write(src.read())
    return out


def tn_districts(csv_path):
    d = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["State Name(In English)"].strip().upper() == "TAMIL NADU":
                d[r["District code"]] = r["District Name(In English)"].strip().title()
    return d


def resolve(tokens, districts):
    by_name = {v.lower(): k for k, v in districts.items()}
    codes = []
    for t in tokens:
        t0 = t.strip()
        if t0 in districts:
            codes.append(t0); continue
        if t0.lower() in by_name:
            codes.append(by_name[t0.lower()]); continue
        m = difflib.get_close_matches(t0.lower(), by_name.keys(), n=1, cutoff=0.6)
        if not m:
            sys.exit(f"Unknown district '{t0}'. Run with --list to see names.")
        print(f"  '{t0}' -> {districts[by_name[m[0]]]}")
        codes.append(by_name[m[0]])
    return list(dict.fromkeys(codes))


def loaded_codes():
    p = os.path.join(DATA, "names.json")
    if not os.path.exists(p):
        return []
    raw = open(p, "rb").read()
    try:
        names = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:          # file saved in the Windows code page - read it anyway
        names = json.loads(raw.decode("cp1252"))
    return list(names.get("district", {}).keys())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("districts", nargs="*", help="district names or LGD codes")
    ap.add_argument("--list", action="store_true", help="list all Tamil Nadu districts")
    ap.add_argument("--only", action="store_true", help="replace what's loaded instead of adding")
    a = ap.parse_args()

    districts = tn_districts(lgd_csv())
    current = loaded_codes()
    if a.list or not a.districts:
        print(f"{'LGD':>4}  District                     {'(loaded)'}")
        for code, name in sorted(districts.items(), key=lambda x: x[1]):
            print(f"{code:>4}  {name:28s} {'✓' if code in current else ''}")
        if not a.districts:
            print("\nExample: python tools/add_district.py Coimbatore Madurai")
        return

    want = resolve(a.districts, districts)
    codes = want if a.only else list(dict.fromkeys(current + want))
    print("Building for:", ", ".join(districts.get(c, c) for c in codes))

    import pyarrow.parquet as pq
    src = download("parcels")
    t = pq.read_table(src, columns=COLUMNS, filters=[("lgd_district_code", "in", codes)])
    print(f"  {t.num_rows:,} parcels selected")
    if t.num_rows == 0:
        sys.exit("No parcels found for those districts.")
    if t.num_rows > WARN_PARCELS:
        print(f"  ⚠ {t.num_rows:,} parcels – server.py will need about {t.num_rows * 3.2 / 1e6:.1f} GB of RAM. Consider fewer districts.")
    sel = os.path.join(DL, "_selected.parquet")
    pq.write_table(t, sel)
    del t

    py = sys.executable
    subprocess.run([py, os.path.join(HERE, "build_demo_data.py"), sel, lgd_csv(), DATA], check=True)
    subprocess.run([py, os.path.join(HERE, "build_roads.py"), download("highways"), DATA], check=True)
    os.remove(sel)
    if not os.path.exists(os.path.join(DATA, "road_notifications.json")):
        json.dump({"rows": []}, open(os.path.join(DATA, "road_notifications.json"), "w"))
    print("\nDone. Restart the map:  python server.py")


if __name__ == "__main__":
    main()