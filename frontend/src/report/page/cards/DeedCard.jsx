import { Card } from "../../bodies/ui/Card.jsx";
import { Kv } from "../../bodies/ui/Kv.jsx";
import { Src } from "../../bodies/ui/Src.jsx";
import { deedSchedule } from "../../logic/deedSchedule.js";

/** one plot's schedule, boundaries and recitals; `n` numbers the item in a report on several surveys */
function Item({ p, f, n }) {
  const d = deedSchedule(p, f);
  return (
    <div className="deed" data-item={n || 1}>
      {n ? <h4>Schedule item {n}</h4> : null}
      <p className="deed-sch">{d.schedule}</p>
      {d.boundaries ? (
        <>
          <h4>Boundaries</h4>
          <Kv rows={d.boundaries} />
        </>
      ) : null}
      {d.recitals.length ? (
        <>
          <h4>Title recitals, oldest first</h4>
          <ol className="deed-rec">
            {d.recitals.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ol>
        </>
      ) : null}
      {d.gaps.length ? (
        <div className="nc">
          <b>To fill in</b>
          {d.gaps.join(" ")}
        </div>
      ) : null}
    </div>
  );
}

/** A draft schedule for the sale deed, from the patta, the map and the EC: plots = [{p, f, label}] */
export function DeedCard({ plots }) {
  const many = plots.length > 1;
  return (
    <Card ic="doc" title="Draft deed schedule" sub="For the purchase deed">
      {plots.map((x, i) => (
        <Item key={x.p.id ?? i} p={x.p} f={x.f} n={many ? i + 1 : 0} />
      ))}
      <Src>
        A draft from the public records for your lawyer to check and complete, not legal wording. The extent and
        boundaries must agree with the patta, the FMB sketch and the parent deed; boundaries from the map are indicative.
      </Src>
    </Card>
  );
}
