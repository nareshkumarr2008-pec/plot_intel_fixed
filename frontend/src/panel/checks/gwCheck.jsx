import Title from "../parts/Title.jsx";
import Note from "../parts/Note.jsx";

// ---------------- groundwater ----------------
export function gwCheck(g) {
  if (!g) return null;
  const cls = "rw small";
  if (g.status === "not_loaded")
    return {
      act: "",
      cls,
      body: (
        <>
          <b className="t">Groundwater check: data not loaded</b>
          <div className="m">
            Download the CGWB well data, run <code>python backend/tools/build_groundwater.py &lt;file&gt;</code>, then restart
            the map server.
          </div>
        </>
      ),
    };
  if (g.status !== "ok")
    return {
      act: "",
      cls,
      body: (
        <>
          <b className="t">Groundwater</b>
          <div>{g.note}</div>
        </>
      ),
    };
  const ch = (w) =>
    w.change_m == null ? "" : ` · ${w.change_m > 0 ? "fell" : "rose"} ${Math.abs(w.change_m)} m ${w.change_note}`;
  return {
    act: "on " + (g.band === "deep" || g.band === "very deep" ? "warn" : "good"),
    cls,
    body: (
      <>
        <Title>
          Groundwater about {g.avg_depth_m} m below ground ({g.band})
        </Title>
        {g.wells.map((w, i) => (
          <div key={i}>
            {w.name || "Well"} {w.type ? "(" + w.type + ")" : ""}: {w.depth_m} m · {w.distance_km} km away
            {w.date ? " · " + w.date : ""}
            {ch(w)}
          </div>
        ))}
        <Note>{g.source}. Regional wells, not a reading on this plot.</Note>
      </>
    ),
  };
}
