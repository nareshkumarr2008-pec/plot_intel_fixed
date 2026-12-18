// Flood hazard zones, OpenStreetMap railway, aerodrome, quarry and defence land, and the TNGIS reserve forests,
// sanctuaries, eco-sensitive zones, HACA area and SIPCOT estates, and ASI monuments and Ramsar wetlands, from the plot info.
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

/** The laws the heritage checks print next to their findings. */
export const HERITAGE_RULES = {
  amasr:
    "Ancient Monuments and Archaeological Sites and Remains Act, 1958 (as amended in 2010), sections 20A and 20B: no new construction within 100 m of a protected monument's limits (prohibited area); building in the next 200 m (regulated area) needs permission given on the National Monuments Authority's advice.",
  wetlands:
    "Wetlands (Conservation and Management) Rules, 2017, rule 4(2): a notified wetland such as a Ramsar site may not be converted to other uses or encroached, and no permanent construction other than boat jetties is allowed within 50 m of its mean high flood level of the past ten years.",
};

const covered = (Z, what) =>
  Z.coverage?.listed ? ` (${Z.coverage.mapped} of ${Z.coverage.listed} ${what} in Tamil Nadu are on the map)` : "";
const ref = (x) => (x?.kind && /\d/.test(x.kind) ? ` (${x.kind})` : "");

const asiMonument = {
  id: "asi_monument",
  label: "ASI protected monument",
  record: "heritage",
  source: (p) => p.asi_monument?.source || "ASI monuments (Wikidata)",
  resolve(p) {
    const Z = p.asi_monument;
    if (!Z || !["inside", "near", "clear"].includes(Z.status))
      return { status: NOT_CHECKED, finding: "ASI protected monuments not checked", badge: "Not checked" };
    const x = [...(Z.inside || []), ...(Z.near || [])][0];
    const d = x?.distance_m ?? 0;
    const at = x ? `${itemName(x)}${ref(x)}, ${distanceText(d)} from the plot` : "";
    const point = "The distance is to the monument's mapped point; its protected limits can reach closer.";
    const office = "Confirm the protected limits with the ASI circle office or the National Monuments Authority";
    if (x && d <= 100)
      return {
        status: ADVERSE,
        severity: MODERATE,
        floor: "MEDIUM",
        finding: `Within 100 m of an ASI protected monument: ${at}`,
        badge: "Prohibited area",
        action: `New construction is not allowed within 100 m of the monument's protected limits. ${office} before paying anything.`,
        rule: HERITAGE_RULES.amasr,
      };
    if (x && d <= 300)
      return {
        status: CONFIRM,
        severity: MODERATE,
        finding: `Within 300 m of an ASI protected monument: ${at}`,
        badge: "Regulated area",
        action: `Building here needs permission (an NOC) on the National Monuments Authority's advice, and may be refused. ${point} ${office}.`,
        rule: HERITAGE_RULES.amasr,
      };
    if (x)
      return {
        status: CONFIRM,
        severity: MINOR,
        finding: `ASI protected monument nearby: ${at}`,
        badge: "Nearby",
        action: `${point} ${office}.`,
        rule: HERITAGE_RULES.amasr,
      };
    return {
      status: CLEAR,
      finding: `No mapped ASI monument within ${distanceText(Z.near_m)}${covered(Z, "national monuments")}`,
      badge: "None mapped",
    };
  },
};

const ramsar = {
  id: "ramsar",
  label: "Ramsar wetland",
  record: "heritage",
  source: (p) => p.ramsar?.source || "Ramsar sites (Tamil Nadu State Wetland Authority)",
  resolve(p) {
    const Z = p.ramsar;
    if (!Z || !["inside", "near", "clear"].includes(Z.status))
      return { status: NOT_CHECKED, finding: "Ramsar wetlands not checked", badge: "Not checked" };
    const office = "the Tamil Nadu State Wetland Authority and the District Forest Officer";
    if (Z.status === "inside") {
      const x = Z.inside[0];
      return {
        status: ADVERSE,
        severity: CRITICAL,
        floor: "HIGH",
        finding: `Ramsar wetland on the plot: ${itemName(x)}, ${zoneWhere(x)} (approximate)`,
        badge: "On the plot",
        action: `Do not pay. A Ramsar wetland may not be converted or built on. Confirm the wetland boundary with ${office}.`,
        rule: HERITAGE_RULES.wetlands,
      };
    }
    if (Z.status === "near") {
      const x = Z.near[0];
      return {
        status: CONFIRM,
        severity: MODERATE,
        finding: `Ramsar wetland within ${distanceText(Z.near_m)}: ${itemName(x)}, ${zoneWhere(x)} (approximate)`,
        badge: "Nearby",
        action: `No permanent building is allowed within 50 m of the wetland's high flood level. Ask ${office} where that line runs.`,
        rule: HERITAGE_RULES.wetlands,
      };
    }
    return {
      status: CLEAR,
      finding: `No mapped Ramsar wetland within ${distanceText(Z.near_m)}${covered(Z, "Ramsar sites")}`,
      badge: "None mapped",
    };
  },
};

export const LOCATION_CHECKS = [flood, railway, aerodrome, quarry, defence];
export const HERITAGE_CHECKS = [asiMonument, ramsar];
export const TNGIS_ZONE_CHECKS = [reserveForest, sanctuary, ecoZone, haca, sipcot];
