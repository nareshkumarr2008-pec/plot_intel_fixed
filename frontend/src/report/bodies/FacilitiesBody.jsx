import { dmy, FAC_RANK } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { br } from "./ui/br.jsx";
import { s } from "./ui/s.js";

export function FacilitiesBody({ f, p }) {
  const fac = f.tngis?.facilities;
  if (!fac) return <NotChecked what="government facilities – part of the TNGIS GI Viewer step (Patta + FMB)" />;
  const line = (name, km, i) =>
    i === 0 ? (
      <>
        <b>{s(name)}</b> · {km} km
      </>
    ) : (
      `${s(name)} · ${km} km`
    );
  const rows = Object.entries(fac)
    .filter(([, v]) => v.length)
    .map(([k, v]) => ({
      rank: FAC_RANK(k),
      row: [k, br(v.map((x, i) => line(x.name, x.km, i)))],
    })); // every place TNGIS lists
  // TNGIS has no college list: add colleges from the OpenStreetMap layer, right after schools
  const col = p?.nearby?.places?.college?.items || [];
  if (col.length)
    rows.push({
      rank: 1,
      row: [
        <>
          Colleges / universities <small>(OpenStreetMap)</small>
        </>,
        br(col.map((x, i) => line(x.name || "(name not mapped)", (+x.km).toFixed(2), i))),
      ],
    });
  rows.sort((a, b) => a.rank - b.rank); // stable: the rest keep TNGIS's order
  const sorted = rows.map((r) => r.row);
  const none = Object.entries(fac)
    .filter(([, v]) => !v.length)
    .map(([k]) => k);
  return (
    <>
      <Kv rows={sorted.length ? sorted : [["Facilities", "None listed"]]} />
      {none.length ? <Src>{`None listed for: ${none.join(", ")}.`}</Src> : null}
      <Src>{`Source: TNGIS Tamil Nilam – GI Viewer (N-Facility), read ${dmy(f.tngis.when)}. Distances as shown by TNGIS.`}</Src>
    </>
  );
}
