import { Card } from "../../bodies/ui/Card.jsx";
import { AregBody } from "../../bodies/AregBody.jsx";
import { T } from "../T.jsx";

export function AregCard({ f }) {
  const av = f.areg?.land?.verdict;
  const badge =
    av === "restricted"
      ? T("Restricted", "bad")
      : av === "private"
        ? T("Private", "ok")
        : f.areg
          ? T("Confirm", "warn")
          : T("Not checked", "grey");
  return (
    <Card
      ic="doc"
      title="Land classification"
      sub="A-Register: private, government, temple or water body"
      badge={badge}
    >
      <AregBody f={f} />
    </Card>
  );
}
