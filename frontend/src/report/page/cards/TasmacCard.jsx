import { kmText } from "../../../lib/format.js";
import { Card } from "../../bodies/ui/Card.jsx";
import { TasmacBody } from "../../bodies/TasmacBody.jsx";
import { T } from "../T.jsx";

export function TasmacCard({ p }) {
  const TS = p.tasmac;
  const badge =
    !TS || TS.status === "not_loaded"
      ? T("Not checked", "grey")
      : TS.status === "none_near"
        ? T("None mapped near", "ok")
        : T(TS.nearest.on_plot ? "On the plot" : kmText(TS.nearest.distance_m), TS.nearest.distance_m <= 500 ? "warn" : "ok");
  return (
    <Card ic="plot" title="TASMAC shops" sub="Distance to the nearest TASMAC retail shops" badge={badge}>
      <TasmacBody p={p} />
    </Card>
  );
}
