// What the EC text says beyond loans: survey numbers per entry (entries[].surveys) and Section 47-A remarks
// (loans.stamp_47a), both read by the fetcher's ec_marks.py.

const norm = (s) =>
  String(s ?? "")
    .toUpperCase()
    .replace(/\s+/g, "");

/** "1A2" -> ["1A", "1", ""]: each parent sub-division, nearest first ("" is the whole survey). Mirrors the fetcher. */
export function parentSubs(sub) {
  let s = norm(sub).replace(/^[/-]+|[/-]+$/g, "");
  const out = [];
  while (s) {
    const next = s
      .replace(/[^0-9A-Z]*(?:\d+|[A-Z]+)$/, "")
      .replace(/[/-]+$/, "");
    if (next === s) break;
    out.push(next);
    s = next;
  }
  return out;
}

/**
 * EC entries that name only a parent of this sub-division ("148" for 148/1), not the sub-division itself.
 * null when no entry has its survey numbers read (nothing to judge). `survey`, `subdiv`: what the EC was searched for.
 */
export function parentOnlyEntries(entries, survey, subdiv) {
  const sv = norm(survey);
  const own = subdiv ? `${sv}/${norm(subdiv)}` : sv;
  const parents = new Set(
    parentSubs(subdiv).map((x) => (x ? `${sv}/${x}` : sv)),
  );
  const read = (entries || []).filter((e) => e.surveys?.length);
  if (!read.length) return null;
  return read.filter((e) => {
    const S = e.surveys.map(norm);
    return !S.includes(own) && S.some((x) => parents.has(x));
  });
}

/** Documents of title to collect from the seller: every transfer the EC lists, newest first. */
export const TITLE_KINDS = ["sale", "gift", "partition", "will"];
export function titleDocs(entries) {
  return (entries || []).filter((e) => TITLE_KINDS.includes(e.kind)).reverse();
}
