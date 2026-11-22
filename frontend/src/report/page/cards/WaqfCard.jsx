import { Card } from "../../bodies/ui/Card.jsx";
import { WaqfBody } from "../../bodies/WaqfBody.jsx";
import { T } from "../T.jsx";

export function WaqfCard({ f }) {
  const wqst = f.waqf?.status;
  const badge =
    wqst === "waqf"
      ? T("Waqf land", "bad")
      : wqst === "check"
        ? T("Check", "warn")
        : wqst === "clear"
          ? T("Not listed", "ok")
          : T("Not checked", "grey");
  return (
    <Card ic="doc" title="Waqf Board lands" sub="Tamil Nadu Waqf Board – Waqf Lands List" badge={badge}>
      <WaqfBody f={f} />
    </Card>
  );
}
