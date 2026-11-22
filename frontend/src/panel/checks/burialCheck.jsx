import Title from "../parts/Title.jsx";
import Note from "../parts/Note.jsx";
import NotLoaded from "../parts/NotLoaded.jsx";
import ItemName from "../parts/ItemName.jsx";

// ---------------- burial grounds ----------------
export function burialCheck(b) {
  if (!b) return null;
  const cls = "rw small " + (b.status === "clear" ? "" : b.status);
  if (b.status === "not_loaded")
    return { act: "", cls, body: <NotLoaded what="Burial ground check" cmd="python backend/tools/build_osm_layers.py" /> };
  if (b.status === "inside")
    return {
      act: "on bad",
      cls,
      body: (
        <>
          <Title>Overlaps a burial ground</Title>
          {b.inside.map((x, i) => (
            <div key={i}>
              <ItemName x={x} />: {x.overlap_m2.toLocaleString()} m² ({x.pct}%) of the plot
            </div>
          ))}
          <Note>Map check ({b.source}). The A-Register (Land type) is the official record.</Note>
        </>
      ),
    };
  if (b.status === "near")
    return {
      act: "on warn",
      cls,
      body: (
        <>
          <Title>Burial ground within {b.near_m} m</Title>
          {b.near.map((x, i) => (
            <div key={i}>
              <ItemName x={x} />: {x.distance_m ? x.distance_m + " m away" : "touches the plot"}
            </div>
          ))}
          <Note>
            Local building rules can restrict homes near burial grounds; check with the local body. {b.source}.
          </Note>
        </>
      ),
    };
  return {
    act: "on",
    cls,
    body: (
      <>
        <Title>No mapped burial ground within {b.near_m} m</Title>
        <Note>{b.source}. Small village burial grounds can be missing – the A-Register is the official check.</Note>
      </>
    ),
  };
}
