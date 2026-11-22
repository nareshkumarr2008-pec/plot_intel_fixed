import { Card } from "../../bodies/ui/Card.jsx";
import { BurialBody } from "../../bodies/BurialBody.jsx";
import { T } from "../T.jsx";

export function BurialCard({ p }) {
  const bst = p.burial?.status;
  const badge =
    bst === "inside"
      ? T("Overlap", "bad")
      : bst === "near"
        ? T("Nearby", "warn")
        : bst === "clear"
          ? T("None mapped", "ok")
          : T("Not checked", "grey");
  return (
    <Card
      ic="plot"
      title="Burial grounds"
      sub="Cemeteries, burial grounds and crematoria near the plot"
      badge={badge}
    >
      <BurialBody p={p} />
    </Card>
  );
}
