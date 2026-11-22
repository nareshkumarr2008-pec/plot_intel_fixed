import { Card } from "../../bodies/ui/Card.jsx";
import { NuisanceBody } from "../../bodies/NuisanceBody.jsx";
import { T } from "../T.jsx";

export function NuisanceCard({ p }) {
  return (
    <Card
      ic="plot"
      title="Nuisance & pollution"
      sub="Landfills / dump yards and industrial areas nearby"
      badge={
        p.nearby?.status !== "ok"
          ? T("Not checked", "grey")
          : (p.nearby.warnings || []).length
            ? T("Nearby", "warn")
            : T("None close", "ok")
      }
    >
      <NuisanceBody p={p} />
    </Card>
  );
}
