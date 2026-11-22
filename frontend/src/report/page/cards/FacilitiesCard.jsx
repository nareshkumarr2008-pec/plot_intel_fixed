import { Card } from "../../bodies/ui/Card.jsx";
import { FacilitiesBody } from "../../bodies/FacilitiesBody.jsx";
import { T } from "../T.jsx";

export function FacilitiesCard({ p, f }) {
  return (
    <Card
      ic="plot"
      title="Nearby government facilities"
      sub="Schools, colleges, hospitals, then police, fire, taluk office… (TNGIS)"
      badge={f.tngis?.facilities ? T("Official", "ok") : T("Not checked", "grey")}
    >
      <FacilitiesBody f={f} p={p} />
    </Card>
  );
}
