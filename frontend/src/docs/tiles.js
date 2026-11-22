// What the "Documents and checks" tiles say once something is known about the plot. Pure functions of the
// plot's facts; the tiles re-render from the store, nothing sets DOM classes any more.
//
// A tile is {cls, text}: cls is appended to "act ready" (e.g. "on bad", "on good", "on warn", "").

export const AREG_TXT = {
  restricted: "Restricted land",
  private: "Private (ryotwari)",
  check: "Check land type",
  unknown: "Land type unclear",
};

export function loanTile(F) {
  if (!F?.loans) return { cls: "", text: "Loans in EC" };
  const n = F.loans.open_loans || 0;
  return n
    ? { cls: "on bad", text: `${n} open loan${n > 1 ? "s" : ""}` }
    : { cls: "on good", text: "No open loans" };
}

export function aregTile(F) {
  const L = F?.areg?.land;
  if (!L) return { cls: "", text: "Land type" };
  return {
    cls: `on ${L.verdict === "restricted" ? "bad" : L.verdict === "private" ? "good" : ""}`.trim(),
    text: AREG_TXT[L.verdict] || "A-Register",
  };
}

export function waqfTile(F) {
  const r = F?.waqf;
  if (!r) return { cls: "", text: "Waqf land" };
  return {
    cls: `on ${r.status === "waqf" ? "bad" : r.status === "check" ? "warn" : ""}`.trim(),
    text: r.status === "waqf" ? "Waqf land!" : r.status === "check" ? "Waqf: check" : "Not Waqf-listed",
  };
}
