// Small formatting helpers shared by the map panel, the dialogs and the land report.

/** 1234.5 -> "1,235" (Indian digit grouping, as the report uses). */
export const fmtIN = (n) => Math.round(n).toLocaleString("en-IN");
/** Default-locale rounded number (map panel). */
export const fmt = (n) => Math.round(n).toLocaleString();
/** metres -> "850 m" / "1.25 km" */
export const kmText = (m) => (m < 1000 ? `${m} m` : `${(m / 1000).toFixed(2)} km`);
export const plural = (n, one, many) => (n === 1 ? one : many);

/**
 * Key a plot by names (district|taluk|village|survey), lower-cased. Used for the 30-day saved-records
 * cache, so the same plot never costs another OTP / captcha.
 */
export const plotKey = (p) =>
  [p.district, p.taluk, p.village, p.survey_no]
    .map((x) => String(x || "").trim().toLowerCase())
    .join("|");
