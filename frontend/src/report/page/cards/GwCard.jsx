import { Card } from "../../bodies/ui/Card.jsx";
import { GwBody } from "../../bodies/GwBody.jsx";
import { T } from "../T.jsx";

export function GwCard({ p }) {
  const gw = p.groundwater;
  return (
    <Card
      ic="arrow"
      title="Groundwater"
      sub="Depth to water at the nearest CGWB wells"
      badge={
        gw?.status === "ok"
          ? T(gw.band || "Read", gw.band === "deep" || gw.band === "very deep" ? "warn" : "ok")
          : T("Not checked", "grey")
      }
    >
      <GwBody p={p} />
    </Card>
  );
}
