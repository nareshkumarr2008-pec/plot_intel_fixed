// Flood hazard zones, OpenStreetMap railway, aerodrome, quarry and defence land, and the TNGIS reserve forests,
// sanctuaries, eco-sensitive zones, HACA area and SIPCOT estates, from the plot info.
// "not_loaded" and "not_mapped" mean there is no data, so the check is not checked. OpenStreetMap outlines and
// distances are approximate, and every finding says so.
import { CLEAR, ADVERSE, CONFIRM, NOT_CHECKED, CRITICAL, MODERATE, MINOR } from "./checkStatus.js";
import { distanceText } from "./distanceText.js";

const FLOOD_RANK = { high: "High", moderate: "Moderate", low: "Low" };

const flood = {
  id: "flood_zone",
  label: "Flood hazard",
  record: "flood",
  source: (p) => (p.flood?.source ? `${p.flood.source}${p.flood.licence ? ` (${p.flood.licence})` : ""}` : "Flood hazard map"),
  deny: /\b(not (in )?(a )?flood[- ]prone|no flood (risk|hazard))\b/i,
  resolve(p) {
    const F = p.flood;
    if (!F || !FLOOD_RANK[F.status])
      return {
        status: NOT_CHECKED,
        finding: F?.status === "not_mapped" ? "Flood hazard map does not cover this survey" : "Flood hazard not checked",
        badge: "Not checked",
      };
    const share = (F.zones || []).find((z) => z.zone === F.status)?.pct;
    const finding = `${FLOOD_RANK[F.status]} flood hazard zone${share != null ? ` on ${share}% of the plot` : ""}`;
    const action = "Ask neighbours and the local body about water-logging in past floods, and check the plinth level of nearby buildings.";
    if (F.status === "high") return { status: ADVERSE, severity: MODERATE, finding, badge: "High hazard", action };
    if (F.status === "moderate") return { status: CONFIRM, severity: MINOR, finding, badge: "Moderate hazard", action };
    return { status: CLEAR, finding, badge: "Low hazard" };
  },
};

/** Where a mapped feature lies: "about 40 m of track on the plot", "120 m² (8%) of the plot", "350 m away". */
export const zoneWhere = (x) =>
  x.length_m != null
    ? `about ${x.length_m} m of track on the plot`
    : x.overlap_m2 != null
      ? `${x.overlap_m2} m² (${x.pct}%) of the plot`
      : x.distance_m
        ? `${distanceText(x.distance_m)} away`
        : "touches the plot";

const itemName = (x) => x?.name || x?.kind || "mapped feature";

const zoneCheck = ({ id, label, what, insideStatus, insideSeverity, floor, office, nearWhy, insideWhy = "", record = "osm" }) => ({
  id,
  label,
  record,
  source: (p) => p[id]?.source || (record === "osm" ? "OpenStreetMap" : "TNGIS map layers"),
  resolve(p) {
    const Z = p[id];
    if (!Z || !["inside", "near", "clear"].includes(Z.status)) return { status: NOT_CHECKED, finding: `${label} not checked`, badge: "Not checked" };
    const approx = Z.approximate === false ? "" : " (approximate)";
    if (Z.status === "inside") {
      const x = Z.inside[0];
      return {
        status: insideStatus,
        severity: insideSeverity,
        floor: insideStatus === ADVERSE ? floor : null,
        finding: `Mapped ${what} on the plot: ${itemName(x)}, ${zoneWhere(x)}${approx}`,
        badge: "On the plot",
        action: `${insideWhy ? insideWhy + " " : ""}Confirm the boundary on site and with ${office}.`,
      };
    }
    if (Z.status === "near") {
      const x = Z.near[0];
      return {
        status: CONFIRM,
        severity: MINOR,
        finding: `Mapped ${what} within ${distanceText(Z.near_m)}: ${itemName(x)}, ${zoneWhere(x)}${approx}`,
        badge: "Nearby",
        action: `${nearWhy ? nearWhy + " " : ""}Confirm with ${office}.`,
      };
    }
    const clear = Z.near_m ? `No mapped ${what} within ${distanceText(Z.near_m)}` : `Not in a mapped ${what}`;
    return { status: CLEAR, finding: `${clear}${approx}`, badge: Z.near_m ? "None mapped" : "Not in one" };
  },
});

const railway = zoneCheck({
  id: "railway",
  label: "Railway land",
  what: "railway",
  insideStatus: ADVERSE,
  insideSeverity: MODERATE,
  floor: "MEDIUM",
  office: "the Southern Railway divisional office",
  nearWhy: "Building close to railway land can need a no-objection certificate from the Railways.",
});
const aerodrome = zoneCheck({
  id: "aerodrome",
  label: "Aerodrome",
  what: "aerodrome",
  insideStatus: ADVERSE,
  insideSeverity: MODERATE,
  floor: null,
  office: "the Airports Authority of India",
  nearWhy: "A building near an aerodrome can need a height clearance (AAI NOCAS).",
});
const quarry = zoneCheck({
  id: "quarry",
  label: "Quarry",
  what: "quarry",
  insideStatus: CONFIRM,
  insideSeverity: MODERATE,
  office: "the Department of Geology and Mining",
  nearWhy: "Blasting, dust and heavy vehicles can affect plots near a working quarry.",
});
const defence = zoneCheck({
  id: "defence",
  label: "Defence land",
  what: "defence land",
  insideStatus: ADVERSE,
  insideSeverity: MODERATE,
  floor: "MEDIUM",
  office: "the Defence Estates Officer",
  nearWhy: "Building next to defence land can need a no-objection certificate from the local military authority.",
});

const tngis = (def) => zoneCheck({ ...def, record: "tngis_maps" });

const reserveForest = tngis({
  id: "reserve_forest",
  label: "Reserve forest",
  what: "reserve forest",
  insideStatus: ADVERSE,
  insideSeverity: CRITICAL,
  floor: "HIGH",
  office: "the District Forest Officer",
  insideWhy: "Do not pay. Reserve forest is government forest land and cannot be bought.",
  nearWhy: "Land next to a reserve forest: fix the forest boundary before fencing or building.",
});
const sanctuary = tngis({
  id: "sanctuary",
  label: "Wildlife sanctuary",
  what: "wildlife sanctuary or protected area",
  insideStatus: ADVERSE,
  insideSeverity: CRITICAL,
  floor: "HIGH",
  office: "the District Forest Officer",
  insideWhy: "Do not pay. Land inside a sanctuary or national park is under the Wildlife (Protection) Act.",
  nearWhy: "The plot touches a protected area.",
});
const ecoZone = tngis({
  id: "eco_zone",
  label: "Eco-sensitive zone",
  what: "eco-sensitive zone",
  insideStatus: CONFIRM,
  insideSeverity: MODERATE,
  office: "the District Forest Officer",
  insideWhy: "The zone's notification bans or regulates some activities around the sanctuary; read it for what may be built here.",
  nearWhy: "",
});
const haca = tngis({
  id: "haca",
  label: "Hill Area Conservation Authority area",
  what: "HACA area",
  insideStatus: CONFIRM,
  insideSeverity: MODERATE,
  office: "the local planning authority",
  insideWhy: "Building, layouts and land conversion here need Hill Area Conservation Authority (HACA) approval.",
  nearWhy: "",
});
const sipcot = tngis({
  id: "sipcot",
  label: "SIPCOT industrial estate",
  what: "SIPCOT industrial estate",
  insideStatus: CONFIRM,
  insideSeverity: MODERATE,
  office: "the SIPCOT estate office",
  insideWhy: "SIPCOT allots estate land on long lease; confirm this survey is private land outside its allotment.",
  nearWhy: "An industrial estate nearby brings heavy traffic and can bring noise and pollution.",
});

export const LOCATION_CHECKS = [flood, railway, aerodrome, quarry, defence];
export const TNGIS_ZONE_CHECKS = [reserveForest, sanctuary, ecoZone, haca, sipcot];
