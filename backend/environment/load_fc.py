import json
import os

import shapely
from shapely.errors import ShapelyError
from shapely.geometry import shape


def _read_fc(path):
    """Valid, non-empty geometries of a GeoJSON file, their properties and its top-level fields ([], [], {} if missing)."""
    if not os.path.exists(path):
        return [], [], {}
    with open(path, encoding="utf-8") as f:
        fc = json.load(f)
    geoms, props = [], []
    for ft in fc.get("features", []):
        try:
            g = shapely.make_valid(shape(ft["geometry"]))
        except (KeyError, TypeError, ValueError, AttributeError, ShapelyError):
            continue
        if not g.is_empty:
            geoms.append(g)
            props.append(ft.get("properties") or {})
    return geoms, props, {k: v for k, v in fc.items() if k not in ("type", "features")}


def _load_fc(path):
    geoms, props, meta = _read_fc(path)
    return geoms, props, (shapely.STRtree(geoms) if geoms else None), meta.get("source", "")
