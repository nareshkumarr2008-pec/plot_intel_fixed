"""Build data/heritage_zones.geojson: centrally protected (ASI) monuments and Ramsar wetlands in Tamil Nadu.

  python tools/build_heritage_layers.py                       # query Wikidata, read the outlines from data/
  python tools/build_heritage_layers.py --asi-json saved.json # use a saved Wikidata answer instead of querying

ASI monuments: every Wikidata item with an ASI monument number (P1371) of a national monument ("N-TN-...") located
in Tamil Nadu, with its coordinates (P625). Wikidata is CC0. About two thirds of the listed monuments have
coordinates; the file's meta records how many are listed and how many are located, and the report says so. A point
is the monument's position, not its protected limits.

Ramsar wetlands: the 20 sites on the Tamil Nadu State Wetland Authority's list (tnswa.tn.gov.in/ramsar-convention.php,
read 17 Dec 2026), each drawn with the outline that matches it by exact name near the site in data/tngis_zones.geojson
(TNGIS sanctuaries and reserve forests), data/tngis_water.geojson or data/water_bodies.geojson (OpenStreetMap). Each
match was checked against the site's official area. Sites with no matching outline are listed in the meta.
"""
import argparse
import datetime
import json
import math
import os
import sys
import urllib.parse
import urllib.request

import shapely
from shapely.geometry import mapping, shape

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(DATA, "heritage_zones.geojson")
WIKIDATA = "https://query.wikidata.org/sparql"
UA = {"User-Agent": "PlotIntel-data-build/1.0 (heritage layers)", "Accept": "application/sparql-results+json"}
QUERY = """SELECT ?item ?asi ?itemLabel ?coord WHERE {
  ?item wdt:P1371 ?asi . ?item wdt:P131* wd:Q1445 .
  OPTIONAL { ?item wdt:P625 ?coord }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""
NEAR_KM = 25        # an outline must lie this close to the site's known position

# (name, district, Ramsar site number, designated, area in ha, (lat, lon) or None, [(file, kind, names)])
RAMSAR = [
    ("Point Calimere Wildlife and Bird Sanctuary", "Nagapattinam and Tiruvarur", "1210", "19-08-2002", 38500, (10.32, 79.60),
     [("tngis_zones", "sanctuary", ("POINT CALIMERE WLS BLOCK A", "POINT CALIMERE WLS BLOCK B", "POINT CALIMER BLOCK-B"))]),
    ("Gulf of Mannar Marine Biosphere Reserve", "Ramanathapuram", "2472", "08-04-2022", 52671.88, None, []),
    ("Vembannur Wetland Complex", "Kanniyakumari", "2474", "08-04-2022", 19.75, None, []),
    ("Vellode Bird Sanctuary", "Erode", "2475", "08-04-2022", 77.185, (11.25, 77.65), [("tngis_zones", "sanctuary", ("VELLODE BS",))]),
    ("Udhayamarthandapuram Bird Sanctuary", "Tiruvarur", "2476", "08-04-2022", 43.77, (10.45, 79.555),
     [("tngis_zones", "sanctuary", ("UDAYAMARTHANDAPURAM BS",))]),
    ("Vedanthangal Bird Sanctuary", "Chengalpattu", "2477", "08-04-2022", 40.35, (12.545, 79.856),
     [("tngis_zones", "sanctuary", ("VEDANTHANGAL BS",))]),
    ("Koonthankulam Bird Sanctuary", "Tirunelveli", "2479", "08-11-2021", 72.04, (8.495, 77.756),
     [("water_bodies", None, ("Koonthankulam",))]),
    ("Karikili Bird Sanctuary", "Chengalpattu", "2480", "08-04-2022", 58.44, (12.599, 79.843), [("tngis_zones", "sanctuary", ("KARIKILI BS",))]),
    ("Pallikaranai Marsh Reserve Forest", "Chennai", "2481", "08-04-2022", 1247.54, (12.93, 80.22),
     [("water_bodies", None, ("Pallikaranai Marsh",))]),
    ("Pichavaram Mangrove", "Cuddalore", "2482", "08-04-2022", 1478.64, (11.43, 79.79),
     [("tngis_zones", "reserve_forest", ("PITCHAVARAM", "PITCHAVARAM EXTN", "KILLAI"))]),
    ("Kanjirankulam Bird Sanctuary", "Ramanathapuram", "2486", "08-04-2022", 96.89, (9.358, 78.479),
     [("tngis_zones", "sanctuary", ("KANJIRANKULAM BS",))]),
    ("Chitrangudi Bird Sanctuary", "Ramanathapuram", "2491", "08-11-2021", 260.47, (9.333, 78.481),
     [("tngis_zones", "sanctuary", ("CHITRANGUDI BS",))]),
    ("Suchindram Theroor Wetland Complex", "Kanniyakumari", "2492", "08-04-2022", 94.23, (8.165, 77.46),
     [("tngis_water", None, ("Suchindrum kulam", "Theroor kulam"))]),
    ("Vaduvur Bird Sanctuary", "Tiruvarur", "2493", "08-04-2022", 112.64, (10.703, 79.317), [("tngis_water", None, ("Vaduvur",))]),
    ("Karaivetti Bird Sanctuary", "Ariyalur", "2537", "24-05-2023", 453.7, (10.98, 79.046), [("tngis_zones", "sanctuary", ("KARAIVETTY BS",))]),
    ("Longwood Shola Reserved Forest", "The Nilgiris", "2538", "24-05-2023", 116.007, (11.438, 76.878),
     [("tngis_zones", "reserve_forest", ("LONGWOOD",))]),
    ("Nanjarayan Bird Sanctuary", "Tiruppur", "", "16-01-2024", 125.865, None, []),
    ("Kazhuveli Bird Sanctuary", "Villupuram", "2548", "16-01-2024", 5151.6, (12.11, 79.85), [("water_bodies", None, ("Kazhuveli Lake",))]),
    ("Sakkarakottai Bird Sanctuary", "Ramanathapuram", "2561", "15-07-2024", 230.49, (9.344, 78.822),
     [("tngis_zones", "sanctuary", ("SAKKARAKOTTAI BS",))]),
    ("Therthangal Bird Sanctuary", "Ramanathapuram", "2562", "15-07-2024", 29.295, (9.46, 78.772),
     [("tngis_zones", "sanctuary", ("THEERTHANGAL BS",))]),
]


def km(lat1, lon1, lat2, lon2):
    return math.hypot((lat2 - lat1) * 111.32, (lon2 - lon1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2)))


def hectares(g):
    return g.area * 111320.0 ** 2 * math.cos(math.radians(g.centroid.y)) / 1e4


def asi_points(answer: dict) -> tuple[list[dict], int]:
    """GeoJSON points of the national ASI monuments in a Wikidata answer, and how many national monuments it lists."""
    items, listed = {}, set()
    for b in answer["results"]["bindings"]:
        ref = b["asi"]["value"].strip()
        if not ref.upper().startswith("N-"):
            continue                                    # "S-TN-..." are state monuments: not under the AMASR Act
        listed.add(ref)
        coord = b.get("coord", {}).get("value", "")
        if ref in items or not coord.startswith("Point("):
            continue
        lon, lat = (float(x) for x in coord[6:-1].split())
        items[ref] = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                      "properties": {"kind": "asi_monument", "name": b["itemLabel"]["value"], "ref": ref,
                                     "label": f"ASI monument {ref}", "wikidata": b["item"]["value"].rsplit("/", 1)[-1]}}
    return sorted(items.values(), key=lambda f: f["properties"]["ref"]), len(listed)


def ramsar_outlines(layers: dict) -> tuple[list[dict], list[str]]:
    """One feature per Ramsar site with a matching outline, and the names of the sites without one."""
    out, missing = [], []
    for name, district, no, date, area, at, picks in RAMSAR:
        parts = []
        for fname, kind, names in picks:
            for f in layers[fname]:
                p = f.get("properties") or {}
                if str(p.get("name") or "").strip() not in names or (kind and p.get("kind") != kind):
                    continue
                g = shapely.make_valid(shape(f["geometry"]))
                c = g.centroid
                if g.geom_type in ("Polygon", "MultiPolygon") and km(c.y, c.x, *at) <= NEAR_KM:
                    parts.append(g)
        if not parts:
            missing.append(name)
            continue
        g = shapely.unary_union(parts)
        label = f"Ramsar wetland{f' no. {no}' if no else ''}, designated {date}"
        out.append({"type": "Feature", "geometry": mapping(shapely.set_precision(g, 1e-6)),
                    "properties": {"kind": "ramsar", "name": name, "label": label, "ref": no, "district": district,
                                   "official_ha": area, "outline_ha": round(hectares(g), 1)}})
        print(f"  {name}: {len(parts)} outline(s), {hectares(g):,.0f} ha (official {area:,} ha)")
    return out, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asi-json", help="a saved Wikidata SPARQL answer (JSON) to use instead of querying")
    a = ap.parse_args(argv)
    if a.asi_json:
        with open(a.asi_json, encoding="utf-8") as f:
            answer = json.load(f)
    else:
        url = WIKIDATA + "?" + urllib.parse.urlencode({"query": QUERY})
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
            answer = json.load(r)
    asi, listed = asi_points(answer)
    print(f"ASI monuments: {len(asi)} of {listed} national monuments have a location")
    layers = {}
    for name in ("tngis_zones", "tngis_water", "water_bodies"):
        with open(os.path.join(DATA, f"{name}.geojson"), encoding="utf-8") as f:
            layers[name] = json.load(f)["features"]
    ramsar, missing = ramsar_outlines(layers)
    print(f"Ramsar wetlands: {len(ramsar)} of {len(RAMSAR)} drawn; no outline for: {', '.join(missing)}")
    fc = {
        "type": "FeatureCollection",
        "source": "ASI monument numbers from Wikidata (CC0); Ramsar list from the Tamil Nadu State Wetland Authority, "
                  "outlines from TNGIS and OpenStreetMap",
        "date": datetime.date.today().isoformat(),
        "asi_listed": listed, "asi_located": len(asi),
        "ramsar_listed": len(RAMSAR), "ramsar_mapped": len(ramsar), "ramsar_not_mapped": missing,
        "features": asi + ramsar,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
