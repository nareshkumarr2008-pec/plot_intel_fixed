import { ownership } from "./ownership.js";

// Findings serious enough that a low point total must not hide them.
// Each: { label, floor } where floor is the lowest level the report may show.
export function hardStops(p, f) {
  const out = [];
  const rw = p.road_widening,
    A = f.areg?.land,
    L = f.loans;
  if (rw?.status === "notified") out.push({ label: "Plot notified for acquisition", floor: "HIGH" });
  if (f.waqf?.status === "waqf") out.push({ label: "Listed in the Waqf Board lands list", floor: "HIGH" });
  if (A?.verdict === "restricted") out.push({ label: "A-Register marks the land as restricted", floor: "HIGH" });
  if (L?.open_loans > 0)
    out.push({ label: `${L.open_loans} open loan${L.open_loans > 1 ? "s" : ""} in the EC`, floor: "MEDIUM" });
  if (ownership(f).match === false) out.push({ label: "Patta owner differs from the EC", floor: "MEDIUM" });
  for (const [what, X] of [["water body", p.water], ["burial ground", p.burial]])
    if (X?.status === "inside" && X.inside.some((x) => x.pct >= 10) && A?.verdict !== "private")
      out.push({ label: `Map shows a large overlap with a ${what}`, floor: "MEDIUM" });
  if (p.power?.status === "crosses") out.push({ label: "HT power line crosses the plot", floor: "MEDIUM" });
  return out;
}
