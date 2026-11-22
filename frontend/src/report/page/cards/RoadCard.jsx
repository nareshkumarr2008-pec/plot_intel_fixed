import { Card } from "../../bodies/ui/Card.jsx";
import { T } from "../T.jsx";
import { RoadBody } from "./RoadBody.jsx";

export function RoadCard({ p }) {
  const rw = p.road_widening;
  const badge = rw
    ? rw.status === "clear"
      ? T("Clear", "ok")
      : rw.status === "corridor"
        ? T("Corridor", "warn")
        : T("Notified", "bad")
    : T("Not checked", "grey");
  return (
    <Card ic="road" title="Road widening check" sub="National highways and acquisition notices" badge={badge}>
      <RoadBody rw={rw} onMap={!!p.geometry} />
    </Card>
  );
}
