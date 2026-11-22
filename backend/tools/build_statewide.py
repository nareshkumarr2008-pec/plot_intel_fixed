"""Build ALL of Tamil Nadu for the map – one file per district, loaded only when you look at it.

  python tools/build_statewide.py              # all 38 districts (first run: 1–2 hours, ~3 GB disk)
  python tools/build_statewide.py --rebuild    # rebuild districts that are already built
  python tools/build_statewide.py Coimbatore   # (re)build only these districts, then refresh the index

Uses the same downloads as add_district.py (TNGIS cadastral snapshot ~740 MB, LGD village list,
NH lines). Writes:
  data/districts/<lgd code>/parcels.parquet, villages.geojson, names.json   – one folder per district
  data/districts/index.json        – district names, outlines' bounding boxes, plot counts
  data/districts/outlines.geojson  – district outlines (shown when zoomed out)
  data/villages_index.json         – every village (name, taluk, district, centre) for search
  data/names.json, data/highways.geojson
When data/districts/index.json exists, server.py runs in statewide mode (districts load on demand;
MAX_DISTRICTS=3 stay in memory). Delete that file to go back to the old single-file mode.

About 770,000 plots in the source have no LGD district code but do have the TN revenue district code;
they are put back in their district using the revenue -> LGD district mapping seen in the other plots.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely
from shapely.geometry import mapping, shape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import add_district as A   # noqa: E402  (downloads, LGD names)

DATA = A.DATA
DIST = os.path.join(DATA, "districts")


def revenue_to_lgd(src, valid):
    """Revenue district code -> LGD district code, from plots that have both."""
    t = pq.read_table(src, columns=["lgd_district_code", "district_code"])
    m = collections.defaultdict(collections.Counter)
    for a, b in zip(t.column("lgd_district_code").to_pylist(), t.column("district_code").to_pylist()):
        if a in valid and b:
            m[str(b).split("/")[0].strip()][a] += 1
    return {k: c.most_common(1)[0][0] for k, c in m.items()}


def district_table(src, code, rev_map):
    """All plots of one district: those with its LGD code + those without any LGD code whose revenue code maps to it."""
    t = pq.read_table(src, columns=A.COLUMNS, filters=[("lgd_district_code", "=", code)])
    revs = {r for r, l in rev_map.items() if l == code}
    if revs:
        nul = pq.read_table(src, columns=A.COLUMNS, filters=pc.field("lgd_district_code").is_null())
        dc = [str(x or "").split("/")[0].strip() for x in nul.column("district_code").to_pylist()]
        add = nul.filter(pa.array([d in revs for d in dc]))
        if add.num_rows:
            add = add.set_column(add.column_names.index("lgd_district_code"), "lgd_district_code",
                                 pa.array([code] * add.num_rows, type=t.schema.field("lgd_district_code").type))
            t = pa.concat_tables([t, add.cast(t.schema)])
    return t


def extents(villages, pad=0.03):
    """District bbox from village centres, ignoring stray mis-coded villages far away (as server.py did)."""
    vs = [(p["lng"], p["lat"]) for p in villages if p.get("n", 0) >= 10] or [(p["lng"], p["lat"]) for p in villages]
    if not vs:
        return None
    mx, my = float(np.median([v[0] for v in vs])), float(np.median([v[1] for v in vs]))
    near = [v for v in vs if abs(v[0] - mx) < 0.8 and abs(v[1] - my) < 0.8] or vs
    return [round(min(v[0] for v in near) - pad, 4), round(min(v[1] for v in near) - pad, 4),
            round(max(v[0] for v in near) + pad, 4), round(max(v[1] for v in near) + pad, 4)]


def build_district(src, code, name, rev_map, lgd):
    out = os.path.join(DIST, code)
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    t = district_table(src, code, rev_map)
    if t.num_rows == 0:
        print(f"  {name}: no plots")
        return
    sel = os.path.join(A.DL, f"_district_{code}.parquet")
    pq.write_table(t, sel)
    n = t.num_rows
    del t
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "build_demo_data.py"), sel, lgd, out], check=True,
                       stdout=subprocess.DEVNULL)
    finally:
        os.remove(sel)
    print(f"  {name}: {n:,} plots ({time.time() - t0:.0f} s)", flush=True)


def merge(districts):
    """index.json, outlines.geojson, villages_index.json, names.json, highways.geojson from the district folders."""
    names = {"district": {}, "taluk": {}, "village": {}}
    index, outlines, vindex = [], [], []
    for code in sorted(os.listdir(DIST)):
        d = os.path.join(DIST, code)
        if not os.path.isfile(os.path.join(d, "parcels.parquet")):
            continue
        nm = json.load(open(os.path.join(d, "names.json"), encoding="utf-8"))
        for k in names:
            names[k].update(nm.get(k, {}))
        vfc = json.load(open(os.path.join(d, "villages.geojson"), encoding="utf-8"))["features"]
        # village -> taluk name (most plots)
        t = pq.read_table(os.path.join(d, "parcels.parquet"), columns=["lgd_village_code", "lgd_taluk_code"])
        vt = collections.defaultdict(collections.Counter)
        for v, tk in zip(t.column("lgd_village_code").to_pylist(), t.column("lgd_taluk_code").to_pylist()):
            vt[v][tk] += 1
        props = []
        for f in vfc:
            p = dict(f["properties"])
            p["d"] = code
            tk = vt.get(p["code"])
            p["t"] = nm.get("taluk", {}).get(tk.most_common(1)[0][0], "") if tk else ""
            props.append(p)
        vindex += props
        dname = districts.get(code) or nm.get("district", {}).get(code, code)
        index.append({"code": code, "name": dname, "bbox": extents(props), "villages": len(props),
                      "parcels": pq.ParquetFile(os.path.join(d, "parcels.parquet")).metadata.num_rows})
        big = [shape(f["geometry"]) for f in vfc if f["properties"].get("n", 0) >= 20] or [shape(f["geometry"]) for f in vfc]
        if big:
            u = shapely.union_all([g.buffer(0.002) for g in big]).buffer(-0.0015).simplify(0.002)
            outlines.append({"type": "Feature", "properties": {"code": code, "name": dname, "kind": "district"},
                             "geometry": json.loads(json.dumps(mapping(u)), parse_float=lambda x: round(float(x), 5))})
    index.sort(key=lambda x: x["name"])
    json.dump({"districts": index, "built": time.strftime("%Y-%m-%d")}, open(os.path.join(DIST, "index.json"), "w", encoding="utf-8"), indent=0)
    json.dump({"type": "FeatureCollection", "features": outlines}, open(os.path.join(DIST, "outlines.geojson"), "w", encoding="utf-8"),
              separators=(",", ":"))
    json.dump(vindex, open(os.path.join(DATA, "villages_index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(names, open(os.path.join(DATA, "names.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # NH lines clipped to Tamil Nadu (the district outlines)
    clip = shapely.union_all([shape(f["geometry"]).buffer(0.002) for f in outlines])
    by = collections.defaultdict(list)
    for f in json.load(open(A.download("highways"), encoding="utf-8"))["features"]:
        if f.get("geometry"):
            g = shape(f["geometry"])
            if g.intersects(clip):
                by[(f["properties"].get("Name") or "NH ?").strip()].append(g.intersection(clip))
    hw = [{"type": "Feature", "properties": {"name": n, "kind": "National Highway"},
           "geometry": json.loads(json.dumps(mapping(shapely.line_merge(shapely.union_all(p)))), parse_float=lambda x: round(float(x), 6))}
          for n, p in sorted(by.items())]
    json.dump({"type": "FeatureCollection", "features": hw}, open(os.path.join(DATA, "highways.geojson"), "w", encoding="utf-8"),
              separators=(",", ":"))
    if not os.path.exists(os.path.join(DATA, "road_notifications.json")):
        json.dump({"rows": []}, open(os.path.join(DATA, "road_notifications.json"), "w"))
    total = sum(d["parcels"] for d in index)
    print(f"\nIndex: {len(index)} districts, {total:,} plots, {len(vindex):,} villages, {len(hw)} national highways.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("districts", nargs="*", help="only these districts (names or LGD codes); default all")
    ap.add_argument("--rebuild", action="store_true", help="rebuild districts already built")
    ap.add_argument("--merge-only", action="store_true", help="only refresh index / search files from existing folders")
    a = ap.parse_args()
    lgd = A.lgd_csv()
    districts = A.tn_districts(lgd)
    os.makedirs(DIST, exist_ok=True)
    if not a.merge_only:
        src = A.download("parcels")
        codes = A.resolve(a.districts, districts) if a.districts else sorted(districts, key=lambda c: districts[c])
        print("Mapping revenue district codes for plots without an LGD district…")
        rev_map = revenue_to_lgd(src, set(districts))
        todo = [c for c in codes if a.rebuild or a.districts or not os.path.isfile(os.path.join(DIST, c, "parcels.parquet"))]
        print(f"Building {len(todo)} district(s) ({len(codes) - len(todo)} already built)…", flush=True)
        t0, failed = time.time(), []
        for i, c in enumerate(todo, 1):
            print(f"[{i}/{len(todo)}]", end=" ", flush=True)
            try:
                build_district(src, c, districts[c], rev_map, lgd)
            except Exception as e:  # noqa: BLE001  keep going; report at the end
                print(f"  {districts[c]}: FAILED ({e})", flush=True)
                failed.append(districts[c])
        print(f"Districts done in {(time.time() - t0) / 60:.0f} min.")
        if failed:
            print(f"⚠ Not built: {', '.join(failed)}. Run again with those names to retry; the rest is usable.")
    merge(districts)
    print("Done. Restart the map:  python server.py")


if __name__ == "__main__":
    main()