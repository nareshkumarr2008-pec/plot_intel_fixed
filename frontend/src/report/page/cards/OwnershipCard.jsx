import { Card } from "../../bodies/ui/Card.jsx";
import { OwnershipBody } from "../../bodies/OwnershipBody.jsx";
import { ownership } from "../../logic.js";
import { T } from "../T.jsx";

export function OwnershipCard({ f }) {
  const own = ownership(f);
  const badge =
    own.match === false
      ? T("Mismatch", "bad")
      : own.match
        ? T("Agrees", "ok")
        : f.patta || f.ec
          ? T("Partial", "warn")
          : T("Not checked", "grey");
  return (
    <Card ic="doc" title="Ownership check" sub="Patta owner and EC transfers" badge={badge}>
      <OwnershipBody f={f} />
    </Card>
  );
}
