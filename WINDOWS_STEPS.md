# Land Viewer – Windows steps

Loaded in this zip: **Pudukkottai + Coimbatore** (318,082 survey parcels).
Every command below is typed in **Command Prompt** (Windows key → type `cmd` → Enter).
Double-clicking the `.bat` files does the same thing.

---

## A. First-time setup (once)

**1. Check Python** (3.10 or newer)
```
python --version
```
If it says "not found": install from https://www.python.org/downloads/, tick **"Add python.exe to PATH"**, then close and reopen Command Prompt.

**2. Unzip and go into the folder**
```
cd %USERPROFILE%\Downloads
tar -xf land-viewer-tn.zip
cd gl-viewer
```

**3. Install the libraries**
```
python -m pip install pyarrow shapely numpy pypdf
```
(or double-click `setup.bat`, which also sets up the document fetcher)

---

## B. Run everything (one click)

Double-click **`start_all.bat`** → opens the fetcher and the map in two windows and Chrome at
`http://localhost:8000` (after `setup.bat` has been run once).
Or run them by hand as below.

## B2. Run the map by hand

**4. Start the map server** – keep this window open
```
python server.py
```
(or double-click `start_map.bat`)
Wait until you see `Open http://localhost:8000` (about 30–60 seconds for two districts).

**5. Open Chrome** → `http://localhost:8000`
- Header dropdown **Go to district…** → Pudukkottai / Coimbatore
- Click any plot → survey number, area, adjoining surveys, road-widening result
- Search: type a village (e.g. `vilath` or `perur`) → pick it → survey no. → **Find**

**Stop:** press `Ctrl + C` in the server window.

---

## C. Patta, FMB and EC (document fetcher)

The map's **Patta**, **FMB** and **EC** buttons need the document fetcher running on port 8001.

### C1. Real fetcher (the `fetcher` folder inside `gl-viewer`)
Once, in PowerShell:
```
cd "$env:USERPROFILE\Downloads\gl-viewer\fetcher"
python -m pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env
```
(or double-click `setup.bat` in `gl-viewer`, which does this and the map's libraries)

Start it (second window, keep open):
```
cd "$env:USERPROFILE\Downloads\gl-viewer\fetcher"
python -m uvicorn main:app --port 8001
```
(or `start_fetcher.bat`, or `start_all.bat` for map + fetcher together)

Check: `http://localhost:8001/health` → `{"status":"ok"}` and `http://localhost:8000/api/docs/status` → `"reachable": true`.
- To **watch** the browser fill the forms: set `PLAYWRIGHT_HEADLESS=false` in `fetcher\.env`, restart.
- If Patta/FMB village lists fail: `python scripts\diagnose_eservices.py` (inside `fetcher`) and read its output.

Then click a plot →
- **Patta**: district/taluk/village picked by code · Survey number (or Patta number) · your mobile → OTP
- **FMB**: same, by survey number → OTP → sketch PDF
- **EC**: finds the right SRO automatically (e.g. Vilathuppatti → Annavasal SRO) → captcha → EC PDF

### C2. Mock (fake data, no government site) – for testing screens only
Instead of C1:
```
cd %USERPROFILE%\Downloads\gl-viewer
python tools\mock_fetcher.py
```
OTP `123456` (Patta/FMB), captcha `ABCD` (EC). **Never show mock data as real.**

---

## D. Add more districts

**8. See all district names**
```
python tools\add_district.py --list
```

**9. Add districts** (stop the map first with Ctrl+C)
```
python tools\add_district.py Madurai Chennai
```
- First time it downloads ~850 MB into a `downloads` folder (about 5–15 minutes); later runs reuse it.
- It **adds** to what's loaded. To load only certain districts: `python tools\add_district.py --only Chennai`
- Memory: about **3 GB of RAM per 1 million parcels**. Most districts are 100–250 thousand parcels,
  so 3–5 districts is comfortable on an 8–16 GB laptop.

**10. Start the map again**
```
python server.py
```

---

## E. Official road-widening notices (gazette PDF → red plots) – free AI

Turns a land-acquisition notice (NH Act s.3A/3D or TN Highways Act s.15) into "⛔ notified" plots.
Use **Gemini** (reads scanned PDFs too, no OCR needed) or **Groq** (digital PDFs only).

**11. Get a free key**
- Gemini: **aistudio.google.com** → Get API key (starts with `AIza`)  ← recommended
- Groq: console.groq.com → API Keys (starts with `gsk_`)

**12. Set the key** (in the Command Prompt you'll use; repeat after reopening it)
```
cd %USERPROFILE%\Downloads\gl-viewer
set GEMINI_API_KEY=AIza-your-key-here
```
(Groq instead: `python -m pip install pypdf` then `set GROQ_API_KEY=gsk_...`)

**13. Dry run first** (shows what it found, saves nothing)
```
python tools\extract_gazette.py C:\path\to\notice.pdf "https://egazette.gov.in/WriteReadData/2026/xxxxx.pdf" --dry-run
```
Check: rows matched, villages not found, any **"CHECK these approximate village matches"**.

**14. Save**, then restart the map (`Ctrl+C`, `python server.py`)
```
python tools\extract_gazette.py C:\path\to\notice.pdf "https://egazette.gov.in/WriteReadData/2026/xxxxx.pdf"
```

| | Gemini free tier | Groq free plan |
|---|---|---|
| Scanned (image) PDFs | ✅ yes | ❌ no – text PDFs only |
| Speed | whole PDF in one request | ~1 page group per minute |
| Your data | **Google may use free-tier inputs to improve its models; humans may review** | Not used for training (Groq terms) |
| Use for | Public gazette notices ✅ | Public gazette notices ✅ |
| Use for EC / patta (owner names) | ❌ not on the free tier | ⚠ check before using |

If both keys are set, Gemini is used. If Gemini says "no free quota for this model":
`set GEMINI_MODEL=gemini-3.5-flash-lite`

Notices with sub-divisions (`88/1`) mark the whole survey `88` on the map and show `88/1` in the panel.
Where to find notices: egazette.gov.in (Ministry of Road Transport & Highways, s.3A/3D),
gazettetracker.com/location/tamil-nadu/<district>, TN Gazette (stationeryprinting.tn.gov.in, s.15).

---

## Problems

| Problem | Fix |
|---|---|
| `python` not found | Reinstall Python with "Add python.exe to PATH" ticked; reopen Command Prompt |
| `Address already in use` | `set PORT=8080` then `python server.py`, open `http://localhost:8080` |
| Map grey, no satellite | Chrome needs internet for imagery |
| Footer: "API not reachable" | The server window was closed – run step 4 again |
| Patta/FMB/EC: "Document fetcher not reachable" | Start the fetcher (C1) or the mock (C2) on port 8001 |
| Patta/FMB: certificate / ERR_CERT error | `.env` in the fetcher folder needs `ESERVICES_IGNORE_TLS=true` |
| No OTP SMS arrives | Mock never sends SMS. With the real fetcher: set `PLAYWRIGHT_HEADLESS=false`, watch the form; try the same search by hand on eservices.tn.gov.in |
| Server very slow / out of memory | Too many districts – `python tools\add_district.py --only Pudukkottai` |
| `add_district` download fails | Check internet; delete any `*.part` file in `downloads` and run again |
