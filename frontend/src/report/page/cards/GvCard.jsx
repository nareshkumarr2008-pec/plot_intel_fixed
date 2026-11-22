import { Card } from "../../bodies/ui/Card.jsx";
import { GvBody } from "../../bodies/GvBody.jsx";
import { gvFacts } from "../../logic.js";
import { T } from "../T.jsx";

export function GvCard({ p, f }) {
  return (
    <Card
      ic="coin"
      title="Guideline value & registration cost"
      sub="Government rate for this survey"
      badge={gvFacts(f) ? T("Read", "ok") : T("Not checked", "grey")}
    >
      <GvBody p={p} f={f} />
    </Card>
  );
}
