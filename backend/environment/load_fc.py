import json, os

import shapely
from shapely.geometry import shape


def _load_fc(path):
    if not os.path.exists(path):
        return [], [], None, ""
    with open(path, encoding="utf-8") as f:
        fc = json.load(f)
    geoms, props = [], []
    for ft in fc.get("features", []):
        try:
            g = shapely.make_valid(shape(ft["geometry"]))
        except Exception:
            continue
        if not g.is_empty:
            geoms.append(g)
            props.append(ft.get("properties") or {})
    return geoms, props, (shapely.STRtree(geoms) if geoms else None), fc.get("source", "")
