import { TONE } from "../../lib/status.js";
import Title from "../parts/Title.jsx";
import Note from "../parts/Note.jsx";

const BHUVAN_URL = "https://bhuvan-app1.nrsc.gov.in/gwis/gwis.php";

export function borewellCheck(g) {
  if (!g) return null;
  const bhuvan = g.bhuvan || {};
  const url = bhuvan.portal_url || BHUVAN_URL;
  const coords = bhuvan.coordinates;
  const datasets = bhuvan.datasets || [
    "Groundwater Prospect Zones (1:50,000)",
    "Lithology",
    "Geomorphology",
    "Geological Structures & Lineaments",
    "Groundwater Quality Observations",
  ];
  const hasWells = g.status === "ok" && Array.isArray(g.wells) && g.wells.length > 0;
  return {
    tone: hasWells ? TONE.clear : TONE.confirm,
    cls: "rw small",
    body: (
      <>
        <Title>
          Borewell / Groundwater Prospects{" "}
          {hasWells ? `· ~${g.avg_depth_m} m (${g.band})` : "· No CGWB well within 15 km"}
        </Title>
        {hasWells ? (
          <>
            <div><b>Nearest CGWB observation wells ({g.wells.length}):</b></div>
            {g.wells.map((w, i) => (
              <div key={i}>
                {w.name || "Well"}{w.type ? ` (${w.type})` : ""}: {w.depth_m} m · {w.distance_km} km away
                {w.date ? ` · ${w.date}` : ""}
              </div>
            ))}
          </>
        ) : (
          <div>{g.note || "No CGWB observation well found within 15 km of this plot."}</div>
        )}
        <div style={{ marginTop: 6 }}>
          Official ISRO Bhuvan-Bhujal portal:{" "}
          <a href={url} target="_blank" rel="noopener noreferrer">Open Bhuvan-Bhujal GWIS viewer ↗</a>
        </div>
        {coords && <div>Plot coordinates: lat {coords.lat}, lon {coords.lon}</div>}
        <div>Datasets: {datasets.join(" · ")}</div>
        <Note>
          {bhuvan.limitations ||
            "Regional prospect maps are indicative hydro-geomorphological estimates, not confirmed borewell locations, yields, or plot-level readings. Always conduct a site hydrogeological survey before drilling."}
        </Note>
      </>
    ),
  };
}
