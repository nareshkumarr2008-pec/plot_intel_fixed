# backend/data

This folder is **not in git** (except this file and `road_notifications.json`). It is generated.
On a new machine (for example a fresh EC2 instance) run, from `backend/`:

```bash
python tools/build_all.py            # builds whatever is missing, then runs check_setup
python tools/build_all.py --list     # what exists / what is missing
```

Re-running is safe: steps whose output exists are skipped (`--force` rebuilds).

| File(s) | Made by | Needs | Time / size |
| --- | --- | --- | --- |
| `districts/`, `villages_index.json`, `names.json`, `highways.geojson` | `tools/build_statewide.py` | internet (GitHub: ramSeraph/indian_cadastrals, planemad/india-local-government-directory, datta07/INDIAN-SHAPEFILES) | 1-2 h, ~3 GB disk, ~850 MB download |
| `water_bodies.geojson`, `burial_grounds.geojson`, `power_lines.geojson`, `amenities.geojson` | `tools/build_osm_from_pbf.py` (or `--overpass`: `build_water.py` + `build_osm_layers.py`) | Geofabrik `southern-zone-latest.osm.pbf` (~530 MB), `pip install osmium` | 10-30 min |
| `osm_zones.geojson` (railway tracks and land, aerodromes, quarries, defence land) | `tools/build_osm_from_pbf.py` only (not the `--overpass` path) | the same PBF | same run |
| `flood/` (the downloaded KML and `chennai_flood_hazard.geojson`) | `tools/build_flood_hazard.py` | data.opencity.in "Chennai Flood Hazard Zones Map" (licence listed as public domain). The portal's browser check can refuse scripts: then download the KML in a browser and run with `--from FILE` | ~1 min, ~40 MB |
| `groundwater.json` (+ the two CGWB PDFs it downloads here) | `tools/build_groundwater.py --download` | cgwb.gov.in | ~1 min |
| `tasmac_shops.json` | `tools/build_tasmac.py` (opt-in: `build_all.py --tasmac`) | TASMAC portal; read the terms in `docs/tasmac_findings.md` first | ~2 min |
| `tngis_zones.geojson` (reserve forests, wildlife sanctuaries and other protected areas, eco-sensitive zones, HACA villages, SIPCOT estates), `tngis_water.geojson` (tanks, water bodies, reservoirs, rivers; the water check adds them to OpenStreetMap's), `tngis_local_bodies.geojson` (corporations, municipalities, town and village panchayats, the CUMTA area) | `tools/download_tngis.py <layers>` then `tools/build_tngis_layers.py` (opt-in: `build_all.py --tngis`; `build_tngis_layers.py --list` names the layers) | tngis.tn.gov.in Downloads (no login). Terms: for information only, **commercial use needs TNeGA's approval**: get it before these layers are shown to customers | a few min, ~250 MB download |
| `heritage_zones.geojson` (ASI protected monuments as points, Ramsar wetlands as outlines) | `tools/build_heritage_layers.py`, after the TNGIS and OSM water layers (Ramsar outlines are taken from them) | Wikidata (CC0) for ASI monument numbers and locations, about two thirds of TN's national monuments; the Tamil Nadu State Wetland Authority's list of the 20 Ramsar sites (17 have an outline) | under a min |
| `railway.db` (stations, tracks, Chennai Metro) | `seed_railway_data.py` (run from `backend/`; not in `build_all.py`) | internet (Overpass); `metro/Chennai_Metro_Rail_Station.shp` + `.dbf` placed here by hand | a few min |
| `bus.db` (bus stands and stops) | `seed_bus_data.py` (run from `backend/`; not in `build_all.py`) | `tn_bus_stands_stops.csv` placed here by hand | seconds |
| `acquisition_notices.json` (village, survey numbers, law, purpose and gazette link of every land acquisition notice; the PDFs and their text are kept in `_cache/gazette/`) | `tools/build_acquisition_notices.py` (not in `build_all.py`; re-run to add new issues: only new PDFs are downloaded) | stationeryprinting.tn.gov.in, the extraordinary gazettes since 2008 (1,447 acquisition issues listed in Dec 2026, 58 of them dead links). Owner names in the schedules are not stored | first run ~45 min (one PDF a second, then reading), ~470 MB cache, 2.7 MB output; later runs fetch only new issues |
| `road_notifications.json` | **by hand**, one gazette at a time: `tools/extract_gazette.py` (AI key) | gazette PDF | kept in git |

Survey plots (`districts/*/parcels.parquet`, `parcels.parquet`)
- Source: `TNGIS_TN_Cadastrals.parquet` (740,348,533 bytes), release `tamil-nadu` of ramSeraph/indian_cadastrals,
  scraped from TNGIS (tngis.tn.gov.in). Downloaded to `backend/downloads/` by `tools/add_district.py`.
- Age: about Dec 2024. The oldest TNGIS file in the release is dated 2024-12-30; the parquet was re-uploaded
  2026-03-09 (re-scrape or format conversion is not stated). Sub-divisions made after that are not drawn.
- Licence: CC0 1.0, credit DataMeet and TNGIS. Listed by the publisher as "not-so-open" (scraped).
- Columns kept: LGD and TN revenue district/taluk/village codes, `survey_number`, `sub_division`, `is_fmb`, `geometry`.
- Check for a newer upload: `curl -s https://api.github.com/repos/ramSeraph/indian_cadastrals/releases/tags/tamil-nadu`
  and compare the parquet's size and `updated_at` with the local file.

Notes
- The sources are third-party and change over time: a rebuild next year can differ from today's data
  (the API snapshot tests in `tests/baseline/` describe one specific build).
- Lost data is never a code problem: delete the file and run `build_all.py`.
- `MAX_DISTRICTS` (default 3) is how many districts the server keeps in memory.
