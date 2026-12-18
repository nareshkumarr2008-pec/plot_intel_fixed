// The one-line verdict at the top of the buyer report, in the four approved wordings. It reads the verdict that
// score() already worked out (report/logic/verdict.js), so the line can never disagree with the full report.
//   clear         "No problems found in the 3 records we checked."
//   resolve       "2 things to check before you pay an advance."
//   stop          "Stop: listed as Waqf land."
//   inconclusive  "Get 2 more records to finish the check."   (grey)
// Never "safe": a clear verdict speaks only for the records that were checked.
import { CLEAR, CONFIRM, ADVERSE, NOT_CHECKED } from "./checkStatus.js";
import { freshness } from "./checks.js";

/** the status chip drawn next to each verdict */
export const LINE_STATUS = { clear: CLEAR, resolve: CONFIRM, stop: ADVERSE, inconclusive: NOT_CHECKED };

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** "Listed as Waqf land." -> "listed as Waqf land"; keeps "EC ..." and other capitalised words as they are */
export function reasonText(reason) {
  const t = String(reason || "").trim().replace(/[.\s]+$/, "");
  if (t.length > 1 && /[A-Z]/.test(t[0]) && /[a-z]/.test(t[1])) return t[0].toLowerCase() + t.slice(1);
  return t;
}

/** the records still needed before the check can finish: key checks that are not clear, one per record */
export function missingRecords(checks) {
  const recs = checks.filter((c) => c.key && c.status !== CLEAR).map((c) => c.record || c.id);
  return [...new Set(recs)];
}

/** { id, status, text } for a verdict from verdict() and the checks it was made from */
export function verdictLine(v, checks) {
  const id = v?.id in LINE_STATUS ? v.id : "inconclusive";
  const status = LINE_STATUS[id];
  if (id === "stop") return { id, status, text: `Stop: ${reasonText(v.reasons?.[0]) || "a serious problem was found"}.` };
  if (id === "resolve")
    return { id, status, text: `${plural(Math.max(1, v.reasons?.length || 0), "thing", "things")} to check before you pay an advance.` };
  if (id === "clear")
    return { id, status, text: `No problems found in the ${plural(freshness(checks).length, "record", "records")} we checked.` };
  const n = Math.max(1, missingRecords(checks).length);
  return { id, status, text: `Get ${plural(n, "more record", "more records")} to finish the check.` };
}

/** "14 of 22 checks done" */
export function progress(checks) {
  const done = checks.filter((c) => c.status !== NOT_CHECKED).length;
  return { done, total: checks.length, text: `${done} of ${checks.length} checks done` };
}
