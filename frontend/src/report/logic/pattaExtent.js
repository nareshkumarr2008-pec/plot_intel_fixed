// The extent the patta gives for a survey, in the units buyers use, and its land type in plain words.
import { fmtIN as fmt } from "../../lib/format.js";

const SQFT_PER_SQM = 10.7639,
  SQM_PER_ACRE = 4046.86;

// Tamil Nadu writes extent as hectare - are (. square metre): "0 - 38.50" or "0.45.50" is 0 ha 45 a 50 m², 4,550 m².
// Only these two forms are read: the patta's tax (theervai) cells look like "1.50" and must not be taken for extent.
const EXTENT = [
  /^(\d{1,3})\s*-\s*(\d{1,2})(?:\.(\d{1,2}))?\s*(?:hect(?:ares?)?|ha)?\.?$/i,
  /^(\d{1,3})\.(\d{2})\.(\d{2})\s*(?:hect(?:ares?)?|ha)?\.?$/i,
];

// The land revenue (kist, theervai) the patta assesses on a row: rupees and paise ("1.50"), the first such cell after
// the extent ("235 | 1B | 0 - 48.50 | 1.50 | -- ..."). An uploaded patta carries it in a "Kist (Rs)" column.
const KIST = /^\d{1,5}\.\d{2}$/;

/** m² of an extent cell ("0 - 24.00", "0.24.00 Hect"), or null */
export function extentM2(text) {
  const t = String(text ?? "").trim();
  for (const re of EXTENT) {
    const m = t.match(re);
    if (m) return +m[1] * 10000 + +m[2] * 100 + +(m[3] || 0);
  }
  return null;
}

/** "2,400 m² · 25,833 sq ft · 0.59 acre · 59.3 cents" */
export function extentUnits(m2) {
  const acres = m2 / SQM_PER_ACRE;
  return `${fmt(m2)} m² · ${fmt(m2 * SQFT_PER_SQM)} sq ft · ${acres.toFixed(2)} acre · ${(acres * 100).toFixed(1)} cents`;
}

const sameSub = (a, b) => {
  const x = String(a || "").toUpperCase(),
    y = String(b || "").toUpperCase();
  return !x || !y || x === y;
};

/**
 * The patta rows for this plot's survey and sub-division, with their extent and land revenue: { m2, text, rows, kist }
 * or null; kist is null unless every row gives it. A patta lists every survey under its number, so only the rows
 * naming this survey count. A row's survey is its first cell that is a number ("148", or "148/1"), the sub-division
 * the short cell after it.
 */
export function pattaExtent(patta, p) {
  const hits = [];
  for (const r of patta?.rows || []) {
    if (!Array.isArray(r)) continue;
    const cells = r.map((c) => String(c ?? "").trim());
    const at = cells.findIndex((c) => /^\d{1,4}(\/[0-9A-Za-z]{1,6})?$/.test(c));
    if (at < 0) continue;
    let [sv, sub] = cells[at].split("/");
    if (sub === undefined && /^[0-9A-Za-z]{1,6}$/.test(cells[at + 1] || "") && extentM2(cells[at + 1]) === null) sub = cells[at + 1];
    if (sv !== String(p.survey_no) || !sameSub(sub, p.subdiv)) continue;
    const at2 = cells.findIndex((c) => (extentM2(c) ?? 0) > 0);
    if (at2 < 0) continue;
    const tax = cells.slice(at2 + 1).find((c) => KIST.test(c));
    hits.push({ text: cells[at2], m2: extentM2(cells[at2]), kist: tax === undefined ? null : +tax });
  }
  if (!hits.length) return null;
  const kist = hits.every((h) => h.kist !== null) ? Math.round(hits.reduce((a, h) => a + h.kist * 100, 0)) / 100 : null;
  return { m2: hits.reduce((a, h) => a + h.m2, 0), text: hits.map((h) => h.text).join(" + "), rows: hits.length, kist };
}

/** "₹1.50" */
export const rupees = (n) => "₹" + n.toFixed(2);

/** "The map outline is 31% larger than the patta extent", when they differ by more than a fifth; else "" */
export function mapVsPatta(p, m2) {
  if (!p.geometry || !p.area_sqm || !m2) return "";
  const d = (p.area_sqm - m2) / m2;
  if (Math.abs(d) <= 0.2) return "";
  return `The map outline is ${Math.round(Math.abs(d) * 100)}% ${d > 0 ? "larger" : "smaller"} than the patta extent; the patta and the FMB sketch are the record.`;
}

const TYPES = [
  [/nanjai|nansai|nanchai|நன்செய்|நஞ்சை|\bwet\b/i, "wet (irrigated) land: building on it needs a change of land use"],
  [/manavari|மானாவாரி/i, "rain-fed dry land"],
  [/punjai|punsai|புன்செய்|புஞ்சை|\bdry\b/i, "dry land"],
  [/natham|நத்தம்/i, "village site (natham)"],
  [/poramboke|புறம்போக்கு/i, "government (poramboke) land"],
];

/** The patta's land type in plain words ("dry land"), or "" when it is not one of the usual types */
export const landTypeWords = (t) => TYPES.find(([re]) => re.test(String(t || "")))?.[1] || "";

/** The tenure in plain words from the A-Register reading ("Ryotwari (private land)"), or "" when it does not say */
export function tenureWords(A) {
  const fl = A?.flags || [];
  if (fl.includes("poramboke") || fl.includes("government")) return "Government (poramboke) land";
  if (fl.includes("inam")) return "Inam (land granted by the state: check the grant's terms)";
  if (A?.verdict === "private") return "Ryotwari (private land)";
  if (fl.includes("natham")) return "Natham (village site)";
  return "";
}
