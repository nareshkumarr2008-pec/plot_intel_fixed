import { Card } from "../../bodies/ui/Card.jsx";
import { PowerBody } from "../../bodies/PowerBody.jsx";
import { T } from "../T.jsx";

export function PowerCard({ p }) {
  const pst = p.power?.status;
  const badge =
    pst === "crosses"
      ? T("Over plot", "bad")
      : pst === "corridor"
        ? T("Corridor", "bad")
        : pst === "near"
          ? T("Nearby", "warn")
          : pst === "clear"
            ? T("None mapped", "ok")
            : T("Not checked", "grey");
  return (
    <Card ic="road" title="HT power lines" sub="Overhead lines and towers over or near the plot" badge={badge}>
      <PowerBody p={p} />
    </Card>
  );
}
