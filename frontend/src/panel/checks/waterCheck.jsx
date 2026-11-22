import Title from "../parts/Title.jsx";
import Note from "../parts/Note.jsx";
import NotLoaded from "../parts/NotLoaded.jsx";
import ItemName from "../parts/ItemName.jsx";

// ---------------- water bodies ----------------
export function waterCheck(w) {
  if (!w) return null;
  const cls = "rw small " + w.status;
  if (w.status === "not_loaded")
    return { act: "", cls, body: <NotLoaded what="Water body check" cmd="python backend/tools/build_water.py" /> };
  if (w.status === "inside")
    return {
      act: "on bad",
      cls,
      body: (
        <>
          <Title>Overlaps a water body</Title>
          {w.inside.map((x, i) => (
            <div key={i}>
              <ItemName x={x} />: {Math.round(x.overlap_m2).toLocaleString()} m² ({x.pct}%) of the plot
            </div>
          ))}
          <Note>
            Map check against {w.source}.
            {w.inside.every((x) => x.pct < 10) ? " A small overlap can just be the two maps not lining up." : ""} Confirm
            with the A-Register / FMB.
          </Note>
        </>
      ),
    };
  if (w.status === "near")
    return {
      act: "on warn",
      cls,
      body: (
        <>
          <Title>Within {w.near_m} m of a water body</Title>
          {w.near.map((x, i) => (
            <div key={i}>
              <ItemName x={x} />: {x.distance_m} m away
            </div>
          ))}
          <Note>Buffer zones around tanks and channels can limit building. {w.source}.</Note>
        </>
      ),
    };
  return {
    act: "on",
    cls,
    body: (
      <>
        <Title>No mapped water body on or next to this survey</Title>
        {w.nearest ? (
          <div>
            Nearest mapped: <ItemName x={w.nearest} />, {w.nearest.distance_m} m away
          </div>
        ) : null}
        <Note>
          {w.source}. Small, dry or filled-in tanks can be missing from this map – the A-Register (Land type) is the
          official check.
        </Note>
      </>
    ),
  };
}
