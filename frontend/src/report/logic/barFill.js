/** Width % and modifier class ("z" | "h" | "") of a score bar (legacy .bk > div). */
export const barFill = (c) => ({
  pct: ((c.pts / c.max) * 100).toFixed(0),
  cls: c.pts === 0 ? "z" : c.pts / c.max > 0.6 ? "h" : "",
});
