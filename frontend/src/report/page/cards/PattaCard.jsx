import { Card } from "../../bodies/ui/Card.jsx";
import { StatusTag } from "../StatusTag.jsx";
import { PattaBody } from "./PattaBody.jsx";
import { CheckLines } from "../CheckLines.jsx";

/** `more`: checks read from the patta besides the record itself (wet land) */
export function PattaCard({ p, f, c, more = [] }) {
  return (
    <Card
      ic="doc"
      title="Patta and chitta"
      sub="Revenue Department: owner, extent and land type"
      badge={<StatusTag c={c} />}
    >
      <PattaBody p={p} f={f} />
      <CheckLines checks={more} />
    </Card>
  );
}
