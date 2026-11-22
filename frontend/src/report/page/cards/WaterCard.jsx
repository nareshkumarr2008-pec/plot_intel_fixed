import { Card } from "../../bodies/ui/Card.jsx";
import { WaterBody } from "../../bodies/WaterBody.jsx";
import { T } from "../T.jsx";

export function WaterCard({ p }) {
  const wst = p.water?.status;
  const badge =
    wst === "inside"
      ? T("Overlap", "bad")
      : wst === "near"
        ? T("Nearby", "warn")
        : wst === "clear"
          ? T("None mapped", "ok")
          : T("Not checked", "grey");
  return (
    <Card
      ic="plot"
      title="Water bodies"
      sub="Tanks, ponds, lakes, rivers and canals on or near the plot"
      badge={badge}
    >
      <WaterBody p={p} />
    </Card>
  );
}
