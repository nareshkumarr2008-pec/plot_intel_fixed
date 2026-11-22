import { Card } from "../../bodies/ui/Card.jsx";
import { dmy } from "../../logic.js";
import { T } from "../T.jsx";
import { EcBody } from "./EcBody.jsx";

export function EcCard({ p, f }) {
  const ec = f.ec,
    L = f.loans;
  const badge = ec ? (L?.open_loans ? T("Open loan", "bad") : T("Clear", "ok")) : T("Not checked", "grey");
  return (
    <Card
      ic="coin"
      title="Encumbrance certificate analysis"
      sub={ec ? `Survey ${ec.survey} · ${dmy(ec.from)} – ${dmy(ec.to)}` : "Registration Department"}
      badge={badge}
    >
      <EcBody p={p} ec={ec} L={L} />
    </Card>
  );
}
