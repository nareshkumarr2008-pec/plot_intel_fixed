"""MOCK document fetcher – same endpoints and response shapes as your real fetcher
(routes/ec_routes.py, routes/view_patta_routes.py), with FAKE data. Use it to test the
map's Patta / EC dialogs without touching tnreginet.gov.in or eservices.tn.gov.in.

  python3 tools/mock_fetcher.py          # listens on :8001
  Patta / FMB OTP that works:   123456
  EC captcha that works:  ABCD   (anything else -> retry with a new image)

Spellings differ on purpose from LGD names (e.g. "Illuppur", "Vilathupatti") to exercise
the map's fuzzy pre-selection, just like the real portals do.
"""
import base64, json, re, struct, uuid, zlib, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs


def png(w=140, h=44, seed=0):
    rows = b""
    for y in range(h):
        row = bytes([0])
        for x in range(w):
            v = 255 if ((x // 9 + y // 7 + seed) % 3) else 120
            row += bytes([v, (v + 40 * seed) % 256, 200])
        rows += row
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 120]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj "
       b"4 0 obj<</Length 52>>stream\nBT /F1 14 Tf 20 60 Td (MOCK DOCUMENT - not real) Tj ET\nendstream endobj "
       b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")

# Same JSON shapes as the real fetcher's data/eservices_tn_hierarchy.json and data/ec_tn_hierarchy.json
PATTA_HIER = {"22": {"label": "Pudukkottai", "taluks": {"14/Y": {"label": "Illupur"}, "11/Y": {"label": "Kulathur"},
                                                       "01/Y": {"label": "Pudukkottai"}, "04/Y": {"label": "Thirumayam"}}},
              "12": {"label": "Coimbatore", "taluks": {"13/Y": {"label": "Perur"}, "02/Y": {"label": "Coimbatore North"}}}}
PATTA_VILLAGES = {("22", "14/Y"): [{"value": "036", "label": "Vilathupatti"}, {"value": "025", "label": "Annavasal"},
                                   {"value": "035", "label": "Kudumianmalai"}],
                  ("12", "13/Y"): [{"value": "012", "label": "Perur"}, {"value": "013", "label": "Perur Chettipalayam"}]}
EC_HIER = {"6": {"label": "Trichy", "districts": {"20033": {"label": "Pudukottai", "sros": {
               "20429:1": {"label": "Annavasal"}, "20430:1": {"label": "Iluppur"}, "20436:1": {"label": "Pudukkottai Joint I"}}}}},
           "2": {"label": "Coimbatore", "districts": {"50006": {"label": "Coimbatore South", "sros": {
               "22592:1": {"label": "Coimbatore South Joint 1"}, "20116:0": {"label": "Coimbatore Joint II - Closed"}}}}}}
EC_VILLAGES = {"20429:1": [{"value": "17231", "label": "Vilathuppatty"}, {"value": "17200", "label": "Annavasal"}],
               "20430:1": [{"value": "17263", "label": "Vilappatti"}, {"value": "17238", "label": "Aallathur"}],
               "22592:1": [{"value": "9301", "label": "Perur"}], "20116:0": [{"value": "9001", "label": "Perur"}]}
SESS = {}
OUT = os.path.join(os.path.dirname(__file__), "..", ".mock_downloads")
os.makedirs(OUT, exist_ok=True)


class H(BaseHTTPRequestHandler):
    def j(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        print("mock-fetcher:", a[0] % a[1:] if len(a) > 1 else a)

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        p = u.path
        if p in ("/api/view-patta/hierarchy", "/api/fmb/hierarchy"): return self.j(PATTA_HIER)
        if p in ("/api/view-patta/villages", "/api/fmb/villages"): return self.j(PATTA_VILLAGES.get((q.get("district"), q.get("taluk")), []))
        if p == "/api/ec/find-village":
            k = lambda x: re.sub(r"(.)\1+", r"\1", "".join(c for c in x.lower() if c.isalpha()).replace("y", "i"))
            out = []
            for z, zv in EC_HIER.items():
                for d, dv in zv["districts"].items():
                    for sc, sv in dv["sros"].items():
                        for v in EC_VILLAGES.get(sc, []):
                            if k(v["label"]) == k(q.get("name", "")):
                                hint = k(q.get("district_hint", ""))[:6]
                                out.append({"zone_code": z, "zone": zv["label"], "district_code": d, "district": dv["label"],
                                            "sro_code": sc, "sro": sv["label"], "village_code": v["value"], "village": v["label"],
                                            "score": 1.0, "in_hint_district": k(dv["label"]).startswith(hint)})
            return self.j({"query": q.get("name"), "matches": out, "indexed_villages": 8})
        if p.startswith("/api/fmb/results/"):
            self.send_response(200); self.send_header("Content-Type", "application/pdf"); self.send_header("Content-Length", str(len(PDF)))
            self.end_headers(); self.wfile.write(PDF); return
        if p == "/api/ec/hierarchy": return self.j(EC_HIER)
        if p == "/api/ec/villages": return self.j(EC_VILLAGES.get(q.get("sro"), []))
        if p.startswith(("/api/ec/download/", "/api/view-patta/download/")):
            sid = p.rsplit("/", 1)[-1]
            if sid not in SESS: return self.j({"detail": "File not found or already downloaded."}, 404)
            self.send_response(200); self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", 'attachment; filename="MOCK.pdf"'); self.send_header("Content-Length", str(len(PDF)))
            self.end_headers(); self.wfile.write(PDF); return
        self.j({"detail": "not found"}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        p = urlparse(self.path).path
        if p == "/api/view-patta/start-search":
            key = "survey_no" if body.get("search_by") == "survey" else "patta_no"
            if not all(body.get(k) for k in ("district", "taluk", "village", "mobile_no", key)):
                return self.j({"detail": f"district, taluk, village, mobile_no and {key} are all required"}, 400)
            sid = str(uuid.uuid4()); SESS[sid] = {"kind": "patta", "req": body}
            return self.j({"session_id": sid, "status": "otp_sent"})
        if p == "/api/view-patta/submit-otp":
            s = SESS.get(body.get("session_id"))
            if not s: return self.j({"detail": "Session expired or not found. Please restart the search."}, 404)
            if body.get("otp_text") != "123456":
                return self.j({"status": "failed", "message": "No patta/chitta record was found for this search. The OTP may be incorrect."})
            r = s["req"]
            table = (f"<tr><th>Patta No</th><td>{r.get('patta_no') or '1234'}</td></tr>"
                     f"<tr><th>Village</th><td>{r['village']}</td></tr>"
                     f"<tr><th>Survey No</th><th>Sub Div</th><th>Extent</th><th>Land type</th></tr>"
                     f"<tr><td>{r.get('survey_no') or '516'}</td><td>{r.get('sub_division') or '24'}</td><td>0.45.50 Hect</td><td>Punjai</td></tr>"
                     "<script>alert('should not run')</script>")
            return self.j({"status": "success", "raw_text": "MOCK", "table_html": table,
                           "fields": {"Patta No": r.get("patta_no") or "1234", "Owner": "SAMPLE OWNER (mock)",
                                      "Father/Husband": "SAMPLE (mock)"},
                           "rows": [["Survey No", "Sub Div", "Extent", "Classification"],     # same shape as the real fetcher
                                    [r.get("survey_no") or "516", r.get("sub_division") or "24", "0.45.50", "Punjai"]],
                           "pdf_available": True})
        if p == "/api/fmb/start-search":
            if not all(body.get(k) for k in ("district", "taluk", "village", "survey_no", "mobile_no")):
                return self.j({"detail": "district, taluk, village, survey_no, and mobile_no are all required"}, 400)
            sid = str(uuid.uuid4()); SESS[sid] = {"kind": "fmb", "req": body}
            return self.j({"session_id": sid, "status": "otp_sent"})
        if p == "/api/fmb/submit-otp":
            s_ = SESS.get(body.get("session_id"))
            if not s_: return self.j({"detail": "Session expired or not found. Please restart the search."}, 404)
            if body.get("otp_text") != "123456": return self.j({"detail": "Portal says: Invalid OTP"}, 502)
            r = s_["req"]
            return self.j({"status": "success", "pdf_url": f"/api/fmb/results/FMB_{r['district']}_{r['taluk']}_{r['village']}_{r['survey_no']}.pdf".replace(" ", "_")})
        if p == "/api/ec/start-search":
            if not all(body.get(k) for k in ("zone", "district", "sro", "village", "ec_start_date", "ec_end_date", "survey_no")):
                return self.j({"detail": "zone, district, sro, village, dates and survey_no are required"}, 400)
            sid = str(uuid.uuid4()); SESS[sid] = {"kind": "ec", "req": body, "tries": 0}
            return self.j({"session_id": sid, "captcha_image_base64": base64.b64encode(png()).decode()})
        if p == "/api/ec/submit-captcha":
            s = SESS.get(body.get("session_id"))
            if not s: return self.j({"detail": "Session expired or not found. Please restart the search."}, 404)
            s["tries"] += 1
            if body.get("captcha_text") != "ABCD":
                return self.j({"status": "retry", "message": "Captcha incorrect or page didn't advance. Try again.",
                               "captcha_image_base64": base64.b64encode(png(seed=s["tries"])).decode()})
            return self.j({"status": "success", "download_url": f"/api/ec/download/{body['session_id']}"})
        self.j({"detail": "not found"}, 404)


if __name__ == "__main__":
    port = int(os.environ.get("MOCK_PORT", 8001))
    print(f"MOCK fetcher (fake data) on http://localhost:{port}  | OTP 123456 | captcha ABCD")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
