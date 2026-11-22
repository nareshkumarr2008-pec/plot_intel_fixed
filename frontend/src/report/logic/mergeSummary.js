/**
 * Merge the AI response `j` over the rule-based text `t` (legacy: each field replaces only when present/non-empty).
 * Returns { headline, summary, to_confirm, next_steps, writtenBy, statusText, footer }.
 *   statusText = "Summary written by <writtenBy>" (the legacy badge text after the spark icon)
 *   footer     = the "Summary wording: ..." line at the end of the report
 */
export function mergeSummary(t, j) {
  return {
    headline: j.headline ? j.headline : t.headline,
    summary: j.summary ? j.summary : t.summary,
    to_confirm: j.to_confirm?.length ? j.to_confirm : t.to_confirm,
    next_steps: j.next_steps?.length ? j.next_steps : t.next_steps,
    writtenBy: j.written_by,
    statusText: `Summary written by ${j.written_by}`,
    footer: `Summary wording: written by ${j.written_by} from the facts in this report (no owner names were sent). Scores and checks are computed by rules.`,
  };
}
