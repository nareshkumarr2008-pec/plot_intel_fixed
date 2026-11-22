import { fmt } from "../../lib/format.js";
import Title from "../parts/Title.jsx";
import Note from "../parts/Note.jsx";

// ---------------- road widening ----------------
export function rwCheck(rw) {
  if (!rw) return null;
  const cls = "rw " + rw.status;
  if (rw.status === "notified")
    return {
      act: "on bad",
      cls,
      body: (
        <>
          <Title>Notified for road acquisition</Title>
          {rw.notices.map((n, i) => (
            <div key={i}>
              Survey <b>{n.survey_no}</b>: {n.project || ""} · {n.act_section || ""} · {n.notification_no || ""} (
              {n.date || ""})
              {n.area_to_acquire_m2 ? (
                <>
                  {" · "}
                  <b>{fmt(n.area_to_acquire_m2)} m²</b> to acquire
                </>
              ) : null}
              {n.source_url ? (
                <>
                  {" · "}
                  <a href={n.source_url} target="_blank" rel="noreferrer">
                    notice
                  </a>
                </>
              ) : null}
            </div>
          ))}
        </>
      ),
    };
  if (rw.status === "corridor")
    return {
      act: "on warn",
      cls,
      body: (
        <>
          <Title>Inside {rw.corridor.map((h) => h.road).join(", ")} widening corridor</Title>
          {rw.corridor.map((h, i) => (
            <div key={i}>
              {h.road}: {h.distance_m} m from centre line · <b>{fmt(h.area_60_m2)} m²</b> ({h.pct_60}%) inside 60 m ROW ·{" "}
              {fmt(h.area_45_m2)} m² inside 45 m ROW
            </div>
          ))}
          <Note>{rw.method} Check official 3A/3D or Sec 15 notices before buying.</Note>
        </>
      ),
    };
  return {
    act: "on",
    cls,
    body: (
      <>
        <Title>No NH widening corridor on this survey</Title>
        {rw.nearest_nh ? (
          <div>
            Nearest national highway: {rw.nearest_nh.road}, {(rw.nearest_nh.distance_m / 1000).toFixed(1)} km away
          </div>
        ) : null}
        <Note>Checked: {rw.sources_checked.join(" · ")}. State highway and master-plan widening not yet included.</Note>
      </>
    ),
  };
}
