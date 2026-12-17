import { Card } from "../../bodies/ui/Card.jsx";
import { zoneWhere } from "../../logic/locationChecks.js";
import { StatusTag } from "../StatusTag.jsx";
import { dateTime } from "../../logic/dates.js";

export const LOCATION_IDS = ["flood_zone", "railway", "aerodrome", "quarry", "defence"];
export const ZONE_IDS = ["reserve_forest", "sanctuary", "eco_zone", "haca", "sipcot", "asi_monument", "ramsar"];
export const ZONE_SUB =
  "Reserve forests, wildlife sanctuaries, eco-sensitive zones, the HACA area and SIPCOT estates (TNGIS), ASI protected monuments and Ramsar wetlands";
const LOCATION_SUB = "Flood hazard zones and mapped railway, aerodrome, quarry and defence land";
const LAYER = { flood_zone: "flood" };

function Items({ z }) {
  const items = [...(z?.inside || []), ...(z?.near || [])];
  if (!items.length) return null;
  return (
    <ul className="locitems">
      {items.map((x, i) => (
        <li key={i}>
          {x.name || x.kind}
          {x.name && x.kind ? <small> ({x.kind})</small> : null}: {zoneWhere(x)} {z.approximate ? <small>Approximate</small> : null}
        </li>
      ))}
    </ul>
  );
}

/**
 * Map checks of one kind, one block each. `P`: for each check id, the plot its result came from (the multi-survey
 * report); else `p` for all. `ids`, `title`, `sub`: the location hazards by default.
 */
export function LocationCard({ p, C, P, ids = LOCATION_IDS, title = "Location hazards", sub = LOCATION_SUB }) {
  return (
    <Card ic="plot" title={title} sub={sub}>
      <div className="locs">
        {ids.map((id) => {
          const c = C[id],
            z = (P?.[id] || p)[LAYER[id] || id];
          return (
            <div className="loc" key={id}>
              <div className="lt">
                <b>{c.label}</b>
                <StatusTag c={c} />
              </div>
              <div>{c.finding}</div>
              <Items z={z} />
              <div className="src">
                {c.source}
                {z?.dataset_date ? ` · dataset ${z.dataset_date}` : ""}
                {c.checkedAt ? ` · checked ${dateTime(c.checkedAt)}` : ""}
                {z?.approximate ? " · outlines and distances are approximate" : z?.status && z.status !== "not_loaded" ? " · map outlines: confirm on site" : ""}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
