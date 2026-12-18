// Documents registered per year over the EC period, for the small chart on the EC card. Years with nothing
// registered are kept as empty bars, so a quiet decade shows as a gap.
import { entryTime } from "./titleChain.js";

// the year of an EC period date: ISO ("1994-01-01") or as printed ("01-Jan-1994")
const yearOf = (d) => {
  const m = String(d || "").match(/\b((?:19|20)\d{2})\b/);
  return m ? +m[1] : null;
};

/**
 * { bars: [{ year, n }], max, peak: { year, n }, undated } for the EC entries, or null when fewer than two entries
 * have a date. The years run over the EC period (ec.from to ec.to), widened to any entry outside it.
 */
export function ecYears(ec, entries) {
  const ys = (entries || []).map((e) => entryTime(e)).filter((t) => t != null).map((t) => new Date(t).getUTCFullYear());
  if (ys.length < 2) return null;
  const from = Math.min(yearOf(ec?.from) ?? Infinity, ...ys),
    to = Math.max(yearOf(ec?.to) ?? -Infinity, ...ys);
  const bars = [];
  for (let y = from; y <= to; y++) bars.push({ year: y, n: 0 });
  ys.forEach((y) => bars[y - from].n++);
  const peak = bars.reduce((a, b) => (b.n > a.n ? b : a));
  return { bars, max: peak.n, peak, undated: (entries || []).length - ys.length };
}
