"""Build the map server's TNGIS layers from the TNGIS downloads (tools/download_tngis.py).

  python tools/download_tngis.py Reserve_Forest Protected_Area_Sanctuaries Ecological_Sensitive_Zone \\
      Hill_Area_Conservation_Authority_Boundary SIPCOT_Estate_Outer_Boundary Water_Tank_Boundaries \\
      Reservoir_Locations River Urban_Local_Body_Boundary Panchayat_Village CUMTA_Outer_Boundary
  python tools/build_tngis_layers.py            # writes the three files below from downloads/tngis/
  python tools/build_tngis_layers.py --list     # which layers each file uses and whether they are downloaded

  data/tngis_zones.geojson         reserve forests, wildlife sanctuaries, eco-sensitive zones, HACA, SIPCOT estates
  data/tngis_water.geojson         tanks, reservoirs and rivers (the water check adds them to OpenStreetMap's)
  data/tngis_local_bodies.geojson  corporations and municipalities (by ward), town and village panchayats, CUMTA

Terms of use: TNGIS data is for information only and not for commercial use without TNeGA's approval.
Get that approval before these layers are shown to customers.
"""
import json
import os
import sys

import shapely
from shapely.geometry import mapping

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapefile_read import read_zip  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, "downloads", "tngis")
DATA = os.path.join(HERE, "data")
TERMS = "TNGIS data is for information only; commercial use needs TNeGA's approval."

# output file -> [(TNGIS layer, kind, name fields (first non-empty wins), label, options)]
#   options: "label_from" a field whose value (title-cased) is the label instead; "skip" rows to leave out;
#   "kind_from" (field, {value: kind}) the kind per row (rows with another value are left out);
#   "ward" the field holding the ward number.
NOT_WATER = {"bay", "coast-line"}
OUTPUTS = {
    "tngis_zones.geojson": [
        ("Reserve_Forest", "reserve_forest", ("rf_name",), "Reserve forest", {}),
        ("Protected_Area_Sanctuaries", "sanctuary", ("protected_",), "Protected area", {"label_from": "status"}),
        ("Ecological_Sensitive_Zone", "eco_zone", ("eco_sensit",), "Eco-sensitive zone", {}),
        ("Hill_Area_Conservation_Authority_Boundary", "haca", ("vill_name",), "HACA area", {}),
        ("SIPCOT_Estate_Outer_Boundary", "sipcot", ("sipcot_nam",), "SIPCOT estate", {}),
    ],
    "tngis_water.geojson": [
        ("Water_Tank_Boundaries", "tank", ("tank_name", "name"), "tank", {}),
        ("Reservoir_Locations", "reservoir", ("reservoir_",), "reservoir", {}),
        ("River", "river", (), "river",
         {"skip": lambda row: (row.get("discr_l2") or "").strip().lower() in NOT_WATER}),
    ],
    "tngis_local_bodies.geojson": [
        # every corporation, municipality and town panchayat, by ward; newer than the separate Corporations,
        # Municipality and Town_Panchayat_Boundary layers (Mangadu is a municipality here, as it is since 2021)
        ("Urban_Local_Body_Boundary", "", ("ulb_name",), "", {"ward": "ward_numbe", "kind_from": ("ulb_type", {
            "Corporation": "corporation", "Municipality": "municipality", "Town Panchayat": "town_panchayat"})}),
        ("Panchayat_Village", "village_panchayat", ("Village",), "Village Panchayat", {}),
        ("CUMTA_Outer_Boundary", "cumta", ("boundary",), "CUMTA area", {}),
    ],
}


def _name(row, fields):
    """The first non-empty value among `fields` (matched case-insensitively), tidied: 'CAUVERY WLS_ESZ' stays."""
    low = {k.lower(): v for k, v in row.items()}
    for f in fields:
        v = (low.get(f.lower()) or "").strip()
        if v and v not in ("0", "-", "NA"):
            return v.replace("_", " ").strip()
    return ""


def _feature(g, kind, name, label):
    g = shapely.set_precision(g, 1e-6)                 # about 0.1 m; keeps the files small
    if g.is_empty:
        return None
    return {"type": "Feature", "geometry": mapping(g), "properties": {"kind": kind, "name": name, "label": label}}


def _manifest():
    path = os.path.join(SRC, "manifest.json")
    return {m["name"]: m for m in json.load(open(path, encoding="utf-8"))} if os.path.exists(path) else {}


def build(out, layers, manifest):
    feats, used, dates = [], [], []
    for layer, kind, fields, label, opt in layers:
        path = os.path.join(SRC, layer + ".zip")
        if not os.path.exists(path):
            print(f"  {layer}: not downloaded, skipped")
            continue
        n = 0
        for g, row in read_zip(path):
            if opt.get("skip") and opt["skip"](row):
                continue
            k = kind
            if opt.get("kind_from"):
                field, kinds = opt["kind_from"]
                k = kinds.get((row.get(field) or "").strip())
                if not k:
                    continue
            own = _name(row, (opt["label_from"],)).title() if opt.get("label_from") else ""
            f = _feature(g, k, _name(row, fields), own or label)
            if f and opt.get("ward") and (row.get(opt["ward"]) or "").strip().lstrip("0"):
                f["properties"]["ward"] = row[opt["ward"]].strip().lstrip("0")
            if f:
                feats.append(f)
                n += 1
        used.append(layer)
        if manifest.get(layer, {}).get("last_modified"):
            dates.append(manifest[layer]["last_modified"])
        print(f"  {layer}: {n:,} features as {kind or 'per row'}")
    if not feats:
        print(f"{out}: nothing to write")
        return False
    fc = {"type": "FeatureCollection", "source": "TNGIS (tngis.tn.gov.in)", "layers": used,
          "date": _latest(dates), "terms": TERMS, "features": feats}
    tmp = os.path.join(DATA, out + ".part")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(fc, fh, separators=(",", ":"))
    os.replace(tmp, os.path.join(DATA, out))
    print(f"{out}: {len(feats):,} features, {os.path.getsize(os.path.join(DATA, out)) / 1e6:.1f} MB")
    return True


def _latest(dates):
    """The newest of the servers' Last-Modified dates, as YYYY-MM-DD ('' when none)."""
    from email.utils import parsedate_to_datetime
    parsed = []
    for d in dates:
        try:
            parsed.append(parsedate_to_datetime(d))
        except (TypeError, ValueError):
            pass
    return max(parsed).date().isoformat() if parsed else ""


def main(argv):
    if "--list" in argv:
        for out, layers in OUTPUTS.items():
            print(out)
            for layer, kind, *_ in layers:
                ok = os.path.exists(os.path.join(SRC, layer + ".zip"))
                print(f"  {'have' if ok else 'MISSING':8} {layer} -> {kind or 'kind per row'}")
        return 0
    os.makedirs(DATA, exist_ok=True)
    manifest = _manifest()
    wrote = []
    for out, layers in OUTPUTS.items():
        print(out)
        if build(out, layers, manifest):
            wrote.append(out)
    print(f"\n{len(wrote)} of {len(OUTPUTS)} files written. {TERMS}")
    return 0 if wrote else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
