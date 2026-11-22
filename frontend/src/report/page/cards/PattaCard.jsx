import { Card } from "../../bodies/ui/Card.jsx";
import { T } from "../T.jsx";
import { PattaBody } from "./PattaBody.jsx";

export function PattaCard({ p, f }) {
  return (
    <Card
      ic="doc"
      title="Patta / Chitta"
      sub="Revenue Department: owner, extent and land type"
      badge={f.patta ? T("Read", "ok") : T("Not checked", "grey")}
    >
      <PattaBody p={p} f={f} />
    </Card>
  );
}
