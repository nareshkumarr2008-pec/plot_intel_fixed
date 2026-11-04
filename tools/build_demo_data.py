"""Build demo data for one district from the TN cadastral GeoParquet.
Outputs into gl-viewer/data/:
  parcels.parquet   – survey polygons (WKB) + codes
  villages.geojson  – village outlines (dissolved from parcels, simplified)
  names.json        – LGD code -> English names (district, taluk, village)
Usage: python build_demo_data.py <districts.parquet> <lgd_village_directory.csv> <out_dir>
(Normally run for you by tools/add_district.py.)
"""
import sys, csv, json, os, collections
import pyarrow.parquet as pq
import shapely
from shapely.geometry import mapping

src, lgd_csv, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)

t = pq.read_table(src)
rows = t.drop_columns(["geometry"]).to_pylist()
geoms = shapely.from_wkb(t.column("geometry").to_pylist())
geoms = shapely.make_valid(geoms)

# names from LGD
names = {"district": {}, "taluk": {}, "village": {}}
with open(lgd_csv, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["State Name(In English)"].strip().upper() != "TAMIL NADU":
            continue
        names["district"][r["District code"]] = r["District Name(In English)"].title()
        names["taluk"][r["Subdistrict code"]] = r["Subdistrict Name(In English)"].title()
        names["village"][r["Village code"]] = r["Village Name(In English)"].title()

# village outlines
by_v = collections.defaultdict(list)
v_dist = collections.defaultdict(collections.Counter)
for r, g in zip(rows, geoms):
    if r["lgd_village_code"]:
        by_v[r["lgd_village_code"]].append(g)
        v_dist[r["lgd_village_code"]][r["lgd_district_code"]] += 1
feats = []
bad = [c for c in by_v if c not in names["village"]]
for c in bad:          # invalid / unknown LGD codes (e.g. "0"): keep parcels clickable, no village outline
    by_v.pop(c)
for code, gs in by_v.items():
    u = shapely.union_all(shapely.buffer(gs, 0.00001)).buffer(-0.00001).simplify(0.00004)
    c = u.representative_point()
    feats.append({"type": "Feature",
                  "properties": {"code": code, "name": names["village"].get(code, code), "n": len(gs),
                                 "d": v_dist[code].most_common(1)[0][0],
                                 "lng": round(c.x, 6), "lat": round(c.y, 6)},
                  "geometry": json.loads(json.dumps(mapping(u)), parse_float=lambda x: round(float(x), 6))})
json.dump({"type": "FeatureCollection", "features": feats}, open(f"{out}/villages.geojson", "w"), separators=(",", ":"))

used = {"district": {r["lgd_district_code"] for r in rows}, "taluk": {r["lgd_taluk_code"] for r in rows},
        "village": set(by_v)}
json.dump({k: {c: names[k].get(c, c) for c in used[k] if c} for k in used}, open(f"{out}/names.json", "w"),
          ensure_ascii=False, indent=0)

pq.write_table(t, f"{out}/parcels.parquet")
print(f"{len(rows)} parcels, {len(by_v)} villages ({len(bad)} invalid village codes skipped: {bad[:5]})")
