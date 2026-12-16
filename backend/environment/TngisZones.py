import os

import shapely

from .load_fc import _read_fc
from .MappedZones import MappedZones


class TngisZones(MappedZones):
    """Reserve forests, wildlife sanctuaries, eco-sensitive zones, the HACA area and SIPCOT estates from the TNGIS
    downloads, in data/tngis_zones.geojson (tools/build_tngis_layers.py)."""
    FILE = "tngis_zones.geojson"
    BUILD = "tools/build_tngis_layers.py"
    WHAT = "TNGIS zone data"
    APPROXIMATE = False         # official outlines; the report still asks to confirm them on site
    # check: (feature kinds it reads, "near" distance in m, farthest distance reported in m)
    CHECKS = {
        "reserve_forest": (("reserve_forest",), 100, 1000),   # forest land next door: confirm the boundary
        "sanctuary": (("sanctuary",), 0, 1000),               # the eco-sensitive zone covers what is around it
        "eco_zone": (("eco_zone",), 0, 0),                    # an area rule: on the plot or not
        "haca": (("haca",), 0, 0),                            # an area rule: on the plot or not
        "sipcot": (("sipcot",), 500, 2000),                   # industrial estate nearby: not a legal limit
    }


class LocalBodies:
    """The local body (corporation, municipality, town or village panchayat) whose area holds the plot's centre, and
    whether it is inside the CUMTA area, from data/tngis_local_bodies.geojson (tools/build_tngis_layers.py)."""
    FILE = "tngis_local_bodies.geojson"
    ORDER = ("corporation", "municipality", "town_panchayat", "village_panchayat")

    def __init__(self, data_dir):
        geoms, props, meta = _read_fc(os.path.join(data_dir, self.FILE))
        self.source, self.date = meta.get("source", ""), meta.get("date", "")
        self.geoms, self.props = geoms, props
        self.tree = shapely.STRtree(geoms) if geoms else None

    def stats(self):
        return f"{len(self.geoms):,} local body outlines" if self.tree else "not loaded (run tools/build_tngis_layers.py)"

    def check(self, g):
        if self.tree is None:
            return {"status": "not_loaded"}
        pt = g.representative_point()
        hits = [self.props[int(i)] for i in self.tree.query(pt, predicate="within")]
        bodies = sorted((h for h in hits if h.get("kind") in self.ORDER), key=lambda h: self.ORDER.index(h["kind"]))
        body = bodies[0] if bodies else None
        return {
            "status": "ok" if body else "not_mapped",
            "kind": body["kind"] if body else "",
            "name": body.get("name", "") if body else "",
            "ward": body.get("ward", "") if body else "",
            "cumta": any(h.get("kind") == "cumta" for h in hits),
            "source": self.source,
            "dataset_date": self.date,
        }
