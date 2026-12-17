// Whether the records show a way into the plot: every side of the plot's outline adjoining another survey (of any
// village) means no road or cart track is drawn up to it on the cadastral map.

/** true when the shape was measured and no side is open; false when one is; null when it cannot be told */
export function noRecordedAccess(p) {
  const S = p?.shape;
  if (S?.status !== "ok" || !Array.isArray(S.open_sides)) return null;
  return S.open_sides.length === 0;
}

export const NO_ACCESS_TEXT =
  "Every side of this plot adjoins another survey: the map shows no road or cart track up to it.";
export const NO_ACCESS_STEP =
  "Confirm access to the plot on site, and get the right of way over the neighbouring land in writing in the sale deed: the map shows no road or cart track up to it.";
