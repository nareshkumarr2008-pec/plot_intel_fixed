"""Water bodies and groundwater for a plot – computed on the map server, like road widening.

Data files (optional – each check says "not loaded" when its file is missing):
  data/water_bodies.geojson  polygons (lakes, tanks/eri, ponds/kulam, reservoirs) and lines
                             (rivers, canals, channels). Built by tools/build_water.py from
                             OpenStreetMap, or from the TNGIS water bodies layer if you get it.
  data/groundwater.json      CGWB / India-WRIS observation wells with depth to water.
                             Built by tools/build_groundwater.py from the CGWB CSV or PDF.

One file per class / helper; every name of the former single module is re-exported here.
"""
from .constants import COMPASS, LOOK_M, NEAR_M, TASMAC_WHY, WELL_KM
from .m_per_deg import _m_per_deg
from .deg import _deg
from .load_fc import _load_fc
from .corridor_m import _corridor_m
from .m_per_deg_geodetic import _m_per_deg_geodetic
from .WaterBodies import WaterBodies
from .Groundwater import Groundwater
from .BurialGrounds import BurialGrounds
from .PowerLines import PowerLines
from .Nearby import Nearby
from .TasmacShops import TasmacShops

__all__ = [
    "NEAR_M", "LOOK_M", "WELL_KM", "COMPASS", "TASMAC_WHY",
    "_m_per_deg", "_deg", "_load_fc", "_corridor_m", "_m_per_deg_geodetic",
    "WaterBodies", "Groundwater", "BurialGrounds", "PowerLines", "Nearby", "TasmacShops",
]
