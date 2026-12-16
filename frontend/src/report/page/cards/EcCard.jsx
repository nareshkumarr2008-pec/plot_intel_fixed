import { Card } from "../../bodies/ui/Card.jsx";
import { dmy } from "../../logic.js";
import { StatusTag } from "../StatusTag.jsx";
import { EcBody } from "./EcBody.jsx";
import { CheckLines } from "../CheckLines.jsx";

/** `more`: the checks read from the EC text besides loans (Section 47-A, entries naming only the parent survey) */
export function EcCard({ p, f, c, more = [] }) {
  const ec = f.ec;
  return (
    <Card
      ic="coin"
      title="Encumbrance certificate analysis"
      sub={
        ec
          ? `Survey ${ec.survey} · ${dmy(ec.from)} to ${dmy(ec.to)}`
          : "Registration Department"
      }
      badge={<StatusTag c={c} />}
    >
      <EcBody p={p} ec={ec} L={f.loans} />
      <CheckLines checks={more} />
    </Card>
  );
}
