import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { s } from "./ui/s.js";

const BHUVAN_URL = "https://bhuvan-app1.nrsc.gov.in/gwis/gwis.php";

function BhuvanRef({ bhuvan }) {
  const url = bhuvan?.portal_url || BHUVAN_URL;
  const coords = bhuvan?.coordinates;
  return (
    <Src>
      <>
        ISRO/NRSC Bhuvan-Bhujal (GWIS) groundwater prospects:{" "}
        <a href={url} target="_blank" rel="noopener noreferrer">Open official viewer ↗</a>
        {coords ? ` · lat ${coords.lat}, lon ${coords.lon}` : ""}. Indicative prospect maps, not confirmed borewell locations or yields.
      </>
    </Src>
  );
}

export function GwBody({ p }) {
  const G = p.groundwater;
  if (!G || G.status === "not_loaded")
    return (
      <>
        <NotChecked what="the CGWB well data is not available for this area" />
        <BhuvanRef bhuvan={G?.bhuvan} />
      </>
    );
  if (G.status !== "ok") return (
    <>
      <Src>{s(G.note || "No well nearby")}</Src>
      <BhuvanRef bhuvan={G.bhuvan} />
    </>
  );
  return (
    <>
      <Kv
        rows={[
          ["Average depth to water", `${G.avg_depth_m} m below ground (${s(G.band)})`],
          ...G.wells.map((w, i) => [
            `Well ${i + 1} · ${w.distance_km} km`,
            `${w.depth_m} m${w.date ? " on " + s(w.date) : ""}${w.change_m == null ? "" : ` · ${w.change_m > 0 ? "fell" : "rose"} ${Math.abs(w.change_m)} m ${s(w.change_note)}`}`,
          ]),
        ]}
      />
      <Src>{`Source: ${s(G.source)}. Regional observation wells, not a reading on this plot.`}</Src>
      <BhuvanRef bhuvan={G.bhuvan} />
    </>
  );
}
