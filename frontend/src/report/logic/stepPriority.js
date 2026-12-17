// A priority for each next step, read from its wording, so it works for the standard steps and the drafted ones.

const HIGH = [
  /loan closure|open loan|release for each/i,
  /patta transfer order|mutation/i,
  /A-Register extract certified/i,
  /water body edge/i,
  /TANGEDCO|TANTRANSCO|line'?s voltage|safety corridor/i,
  /Waqf Board in writing/i,
  /eCourts|court case/i,
  /fetch the EC|encumbrance certificate for at least/i,
  /read the patta|patta holder/i,
  /before paying an advance/i,
  /right of way|no recorded access|access to the plot/i,
];
const MEDIUM = [/original title deeds|title deeds/i, /fresh EC/i, /FMB/i, /A-Register/i, /Waqf/i, /NHAI|Highways/i, /GI Viewer/i, /soil test/i];

export const PRIORITY = {
  high: { label: "High", hint: "before any advance", cls: "bad" },
  medium: { label: "Medium", hint: "before registration", cls: "warn" },
};

/** "high", "medium" or "" for one next step */
export function stepPriority(text) {
  const t = String(text || "");
  if (HIGH.some((re) => re.test(t))) return "high";
  if (MEDIUM.some((re) => re.test(t))) return "medium";
  return "";
}

/** the steps with their priority, high first, then medium, then the rest, each group in its own order */
export function prioritised(steps) {
  const rank = { high: 0, medium: 1, "": 2 };
  return (steps || [])
    .map((text, i) => ({ text, i, priority: stepPriority(text) }))
    .sort((a, b) => rank[a.priority] - rank[b.priority] || a.i - b.i);
}
