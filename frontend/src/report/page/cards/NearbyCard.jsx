import { Card } from "../../bodies/ui/Card.jsx";
import { NearbyBody } from "../../bodies/NearbyBody.jsx";
import { T } from "../T.jsx";

export function NearbyCard({ p }) {
  return (
    <Card
      ic="plot"
      title="Location & connectivity"
      sub="Nearest schools, hospitals, transport, IT parks"
      badge={p.nearby?.status === "ok" ? T("Mapped", "ok") : T("Not checked", "grey")}
    >
      <NearbyBody p={p} />
    </Card>
  );
}
