// A draft of the property schedule, boundaries and title recitals for the sale deed, from the records the report
// already holds: the patta (extent, patta number), the map (place and neighbouring surveys by side) and the EC
// (transfers). It is a starting point for the buyer's lawyer, not legal wording.
import { fmtIN as fmt } from "../../lib/format.js";
import { areaUnits, recordsLabel } from "./plot.js";
import { pattaExtent } from "./pattaExtent.js";
import { titleChain } from "./titleChain.js";

const SQFT_PER_SQM = 10.7639;
const SIDES = [
  ["north", "North"],
  ["east", "East"],
  ["south", "South"],
  ["west", "West"],
];
export const NO_SURVEY = "no survey on the map (a road, water course or village boundary: check the FMB sketch)";

/** the patta number from the patta fields ("Patta No", "Patta Number", "பட்டா எண்"), or "" */
export function pattaNumber(patta) {
  const hit = Object.entries(patta?.fields || {}).find(([k]) => /patta\s*(no|number|எண்)|பட்டா\s*எண்/i.test(k));
  return hit ? String(hit[1] ?? "").trim() : "";
}

/** one transfer as a recital: "Kannan transferred the land to Ravi by a sale deed, document 100/1999 dated 10/03/1999." */
export function recital(e, sro = "") {
  const from = e.executant || "The owner named in the EC",
    to = e.claimant || "the buyer named in the EC";
  const kind = String(e.nature || "transfer").trim();
  return (
    `${from} transferred the land to ${to} by ${/^[aeiou]/i.test(kind) ? "an" : "a"} ${kind.toLowerCase()}` +
    `${/deed$/i.test(kind) ? "" : " deed"}, document ${e.doc_no || "number not read"}` +
    `${e.date ? ` dated ${e.date}` : ""}${sro ? `, registered at ${sro} SRO` : ""}${e.extent ? ` (extent ${e.extent})` : ""}.`
  );
}

/**
 * { schedule, extent, mapArea, boundaries: [[side, text]] | null, recitals: [string], gaps: [string] } for one plot.
 * `boundaries` is null when the plot is not on the map; `gaps` lists what the lawyer must fill in.
 */
export function deedSchedule(p, f) {
  const ext = pattaExtent(f.patta, p),
    pn = pattaNumber(f.patta);
  const place = [p.village && `${p.village} village`, p.taluk && `${p.taluk} taluk`, p.district && `${p.district} district`]
    .filter(Boolean)
    .join(", ");
  const office = f.ec?.sro ? ` within the ${f.ec.sro} Sub-Registrar Office${f.ec.reg_district ? ` (${f.ec.reg_district} registration district)` : ""}` : "";
  const extent = ext ? `${ext.text} (hectare - are), that is ${fmt(ext.m2)} m² or about ${fmt(ext.m2 * SQFT_PER_SQM)} sq ft` : "";
  const schedule =
    `All that piece of land in ${place}${office}, comprised in S.No. ${recordsLabel(p, f)}` +
    `${f.areg?.land?.old_survey ? ` (old S.No. ${f.areg.land.old_survey})` : ""}${pn ? `, patta number ${pn}` : ""}` +
    `, measuring ${extent || "[extent as per the patta]"}.`;
  const B = p.boundaries;
  const boundaries = B
    ? SIDES.map(([k, label]) => [label, (B[k] || []).length ? B[k].map((n) => `S.No. ${n}`).join(", ") : NO_SURVEY])
    : null;
  const events = titleChain(f).flatMap((g) => g.events);
  const recitals = events.map((e) => recital(e, e.office || f.ec?.sro));
  const gaps = [];
  if (!ext) gaps.push(f.patta ? "The extent could not be read from the patta: copy it from the patta." : "The patta has not been read: take the extent and patta number from it.");
  if (!B) gaps.push("The plot is not on the map: take the boundaries from the FMB sketch and the parent deed.");
  if (!f.ec) gaps.push("The EC has not been fetched: the title recitals need it.");
  else if (!events.length) gaps.push("No transfer was read from the EC: take the recitals from the parent deeds.");
  return { schedule, extent, mapArea: p.geometry ? `about ${fmt(areaUnits(p).sqft)} sq ft as drawn on the map` : "", boundaries, recitals, gaps };
}
