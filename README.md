# Land Viewer – Survey Number Demo (Tamil Nadu)

**Windows users: follow `WINDOWS_STEPS.md`.** Loaded now: Pudukkottai + Coimbatore (318,082 parcels).

Click anywhere in Pudukkottai district → district, taluk, village (with LGD codes),
survey number, area and adjoining survey numbers, on real survey boundaries.
Or search: village name → survey number.

## Run it (2 minutes)
```bash
cd gl-viewer
pip install -r requirements.txt        # pyarrow, shapely, numpy
python3 server.py                      # loads 183,035 parcels (~20 s)
# open http://localhost:8000
```
Needs internet in the browser for the map library, satellite imagery and label fonts.
If fonts are blocked the boundaries still show; only the numbers on the map disappear.

## Patta / Chitta and EC (your document fetcher)
Click a plot → **Patta**, **FMB** or **EC** button → a dialog opens, pre-filled from the plot
(district / taluk / village / survey no., with portal spellings matched automatically).
The user types the OTP (Patta) or captcha (EC); the PDF comes back through the map server.

The map server forwards `/api/docs/...` to the document fetcher in **`fetcher/`** (see `fetcher/README.md`):
```bash
# terminal 1 – the fetcher
cd fetcher && python -m uvicorn main:app --port 8001
# terminal 2 – the map
FETCHER_URL=http://localhost:8001 python3 server.py        # Windows: set FETCHER_URL=... then python server.py
```
**No fetcher yet / want to test the screens?** Run the mock (fake data, no portals):
```bash
python3 tools/mock_fetcher.py         # port 8001 · OTP 123456 · captcha ABCD
```
Things to check against your real fetcher (they're constants at the top of `docs.js`):
- `/villages` query parameter names (assumed `district`,`taluk` for Patta; `zone`,`district`,`sro` for EC)
- `ec_start_date` / `ec_end_date` are sent as `YYYY-MM-DD`

Still to add before real users: OTP abuse guard (only the logged-in user's verified mobile).

## What's inside
| File | Purpose |
|---|---|
| `index.html` | Map UI (MapLibre GL): basemaps, layers, click panel, village + survey search |
| `data-source.js` | Adapter – the only place the UI learns where data comes from |
| `server.py` | Demo API: `/api/parcel`, `/api/parcels`, `/api/find`, `/api/villages`, `/api/meta` |
| `data/parcels.parquet` | Survey polygons for the loaded districts |
| `data/villages.geojson` | Village outlines dissolved from the parcels |
| `data/names.json` | LGD code → district / taluk / village names |
| `roads.py` | Road-widening check (official notices + modelled NH corridor) |
| `data/highways.geojson` | NH centre lines in the district (NH 32, 36, 38, 336, 536) |
| `data/road_notifications.json` | Official acquisition notices (village + survey no.), empty until you add gazettes |
| `tools/add_district.py` | **Add districts in one command** (downloads + builds everything) |
| `tools/build_demo_data.py` | Builds parcels / villages / names (called by add_district) |
| `tools/build_roads.py` | Clips NH centre lines to the loaded districts (called by add_district) |
| `*.bat` | Windows double-click helpers (setup, start map, mock fetcher, add district, gazette) |
| `fetcher_bridge.py` | Forwards `/api/docs/{ec,patta}/...` to your fetcher (only documented endpoints) |
| `docs.js` | Patta and EC dialogs (pre-fill, OTP / captcha steps, results, PDF links) |
| `tools/mock_fetcher.py` | Fake fetcher with the same API, for testing without the portals |
| `fetcher/` | **Document fetcher** (Patta, FMB, EC) – FastAPI + Playwright, port 8001 |
| `tools/extract_gazette.py` | AI (Gemini or Groq free tiers, or Claude) reads a gazette PDF → rows for road_notifications.json |

## Data source and limits (say this in the meeting)
- Boundaries: TNGIS cadastral layer, from the public snapshot compiled by DataMeet /
  ramSeraph `indian_cadastrals` (tag `tamil-nadu`, file `TNGIS_TN_Cadastrals.parquet`,
  ~6.0 M parcels statewide, records dated 2023–2024).
- Names: Local Government Directory (LGD) village directory.
- **Survey-number level only** – sub-divisions are not in this snapshot for Pudukkottai.
  An approved TNGIS feed would add sub-divisions, ULPIN and the latest changes.
- No owner names, patta, EC – those are Step 2+ and need approved access.
- Area is computed from the digital boundary, not the recorded extent.

## Road widening (how it works)
Every parcel gets one of three results in the panel (and colour on the map):
| Result | Meaning | Source |
|---|---|---|
| ⛔ **Notified** (red) | Village + survey no. is listed in an official acquisition notice | `data/road_notifications.json` from gazette PDFs |
| ⚠ **Corridor** (orange) | Parcel overlaps the standard 4-lane NH right-of-way (60 m, min 45 m) around an existing NH centre line; shows distance from centre line and m² affected | Modelled from NH centre lines (MoRTH data via datta07/INDIAN-SHAPEFILES) |
| ✓ **Clear** | Neither; shows nearest NH and distance | — |

Today: 2,423 parcels in Pudukkottai fall in a modelled NH corridor; 0 official notices loaded.
Adding an official notice:
```bash
export GEMINI_API_KEY=AIza...     # Gemini free tier: reads scanned PDFs too (or GROQ_API_KEY + pip install pypdf)
python3 tools/extract_gazette.py notice.pdf "https://egazette.gov.in/..." --dry-run   # check first
python3 tools/extract_gazette.py notice.pdf "https://egazette.gov.in/..."             # save
# restart server.py
```
Where to find notices: egazette.gov.in (NH Act s.3A/3D, Ministry of Road Transport & Highways),
gazettetracker.com/location/tamil-nadu/pudukkottai, TN Gazette (stationeryprinting.tn.gov.in, Highways Act s.15).
Not yet included: state-highway / master-plan street-alignment widening (CMDA/DTCP), exact NHAI alignments.
The corridor is a risk screen, not an official alignment – say so in the meeting, and ask TNGIS for
their road-width / alignment layers.

## Another district
```bash
python tools/add_district.py --list               # all 38 districts
python tools/add_district.py Madurai Chennai      # add (downloads ~850 MB once into downloads/)
python tools/add_district.py --only Chennai       # replace
```
About 3 GB of server RAM per 1 million parcels (3–5 districts on a laptop).
Whole-state (6 M parcels) needs PostGIS + vector tiles instead of the in-memory server.

## Demo script for the TNGIS meeting (5 minutes)
1. Open on Vilathuppatti, Iluppur. Click survey 516 → same answer as Tamil Nilam GI Viewer.
2. Click an adjoining survey chip → jumps to the neighbour.
3. Search "Vilathuppatti" + "372" → flies to the parcel.
4. Zoom out → village outlines and names for the whole district.
5. Click a plot next to NH 336 near Pudukkottai town (e.g. Nathampannai survey 88) →
   road-widening warning with m² affected. Toggle the road-widening layer.
6. Show the "Next steps" row: Patta, FMB, EC, loans in EC, road widening –
   this is what we build once we have approved access.
7. The ask: commercial-use approval / data-sharing for cadastral layer, sub-divisions
   and ULPIN, plus API access for Patta/FMB.

## Production path (after approval)
PostGIS + vector tiles (Martin) replace `server.py`'s in-memory index;
`data-source.js` keeps the same contract, so the UI doesn't change.
