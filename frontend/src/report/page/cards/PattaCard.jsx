import { Card } from "../../bodies/ui/Card.jsx";
import { StatusTag } from "../StatusTag.jsx";
import { PattaBody } from "./PattaBody.jsx";

export function PattaCard({ p, f, c }) {
  return (
    <Card ic="doc" title="Patta and chitta" sub="Revenue Department: owner, extent and land type" badge={<StatusTag c={c} />}>
      <PattaBody p={p} f={f} />
    </Card>
  );
}
