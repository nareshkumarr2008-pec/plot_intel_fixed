import os

from .load_fc import _read_fc
from .MappedZones import MappedZones


class HeritageZones(MappedZones):
    """Centrally protected (ASI) monuments and Ramsar wetlands in data/heritage_zones.geojson
    (tools/build_heritage_layers.py).

    Monuments are points (Wikidata's location for each ASI monument number), not their protected limits, so a
    distance here is to the point and the real distance to the protected limits can be smaller. Ramsar outlines are
    the sanctuary, forest or lake outline that matches each site; the file's meta lists sites without one."""
    FILE = "heritage_zones.geojson"
    BUILD = "tools/build_heritage_layers.py"
    WHAT = "ASI monument and Ramsar wetland data"
    APPROXIMATE = True
    # check: (feature kinds it reads, "near" distance in m, farthest distance reported in m)
    CHECKS = {
        "asi_monument": (("asi_monument",), 500, 1000),  # prohibited area 100 m, regulated area to 300 m from the limits
        "ramsar": (("ramsar",), 100, 2000),              # no permanent building within 50 m of the high flood level
    }
    COVERAGE = {"asi_monument": ("asi_listed", "asi_located"), "ramsar": ("ramsar_listed", "ramsar_mapped")}

    def __init__(self, data_dir):
        super().__init__(data_dir)
        self.meta = _read_fc(os.path.join(data_dir, self.FILE))[2]

    def check(self, g, name):
        out = super().check(g, name)
        if out["status"] == "not_loaded":
            return out
        listed, mapped = (self.meta.get(k) for k in self.COVERAGE[name])
        out["coverage"] = {"listed": listed, "mapped": mapped}
        if name == "ramsar":
            out["not_mapped"] = self.meta.get("ramsar_not_mapped", [])
        return out
