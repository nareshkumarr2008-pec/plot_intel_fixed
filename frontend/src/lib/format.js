// Number, distance and date formatting shared by the map panel, the dialogs and the land report.

/** 1234567.5 -> "12,34,568" (Indian digit grouping) */
export const fmtIN = (n) => Math.round(n).toLocaleString("en-IN");
/** metres -> "850 m" / "1.25 km" */
export const kmText = (m) => (m < 1000 ? `${m} m` : `${(m / 1000).toFixed(2)} km`);
export const plural = (n, one, many) => (n === 1 ? one : many);

const asDate = (d) => (d instanceof Date ? d : new Date(d));

/** "27 Nov 2026, 12:40 pm" ("" for a missing or invalid date) */
export function fmtWhen(d = new Date()) {
  const t = asDate(d);
  return d == null || isNaN(t) ? "" : t.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

/** "27 Nov 2026" ("" for a missing or invalid date) */
export function fmtDay(d) {
  const t = asDate(d);
  return d == null || isNaN(t) ? "" : t.toLocaleDateString("en-IN", { dateStyle: "medium" });
}

/** Key of a plot in the saved-records cache before sub-divisions were part of it: district|taluk|village|survey. */
export const legacyPlotKey = (p) =>
  [p.district, p.taluk, p.village, p.survey_no]
    .map((x) => String(x || "").trim().toLowerCase())
    .join("|");

/**
 * Key of a plot in the saved-records cache: district|taluk|village|survey|sub-division, lower-cased. 148/1 and 148/2
 * are separate plots on the map, so each keeps its own records; a plot without a sub-division keeps the old key.
 */
export const plotKey = (p) => {
  const sub = String(p.subdiv || "").toLowerCase().replace(/[^0-9a-z]/g, "");
  return legacyPlotKey(p) + (sub ? "|" + sub : "");
};
