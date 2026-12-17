import { Card } from "../../bodies/ui/Card.jsx";
import { PowerBody } from "../../bodies/PowerBody.jsx";
import { Kv } from "../../bodies/ui/Kv.jsx";
import { br } from "../../bodies/ui/br.jsx";
import { StatusTag } from "../StatusTag.jsx";
import { clearance } from "../../logic/htClearance.js";

/** "110 kV: 2.9 m sideways from the nearest wire; 4.6 m above ..." for each voltage over or near the plot, highest first */
export function clearanceLines(P) {
  const all = [...(P?.crosses || []), ...(P?.corridor || []), ...(P?.near || [])];
  return [...new Set(all.map((x) => x.kv).filter((v) => clearance(v)))]
    .sort((a, b) => b - a)
    .map((kv) => {
      const c = clearance(kv);
      return `${kv} kV: ${c.horizontal_m} m sideways from the nearest wire; ${c.vertical_m} m above any part of a building it passes over`;
    });
}

export function PowerCard({ p, c }) {
  const keep = clearanceLines(p.power);
  return (
    <Card ic="road" title="HT power lines" sub="Overhead lines and towers over or near the plot" badge={<StatusTag c={c} />}>
      <PowerBody p={p} />
      {keep.length ? (
        <div id="htClearance">
          <Kv rows={[["Clearance a building must keep", br(keep)]]} />
          <div className="src">
            CEA (Measures relating to Safety and Electric Supply) Regulations, 2023, regulation 63. No building may go under
            the line. The distances on the map run from the line&apos;s centre to the plot boundary; the clearance is from the
            nearest wire at its widest swing, so measure it on site.
          </div>
        </div>
      ) : null}
    </Card>
  );
}
