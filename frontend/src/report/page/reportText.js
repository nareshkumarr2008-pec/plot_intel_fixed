import {
  mergeSummary,
  summaryOffFooter,
  SUMMARY_OFF_TEXT,
  SUMMARY_PENDING_TEXT,
  SUMMARY_RULES_FOOTER,
} from "../logic.js";
import { contradictsLevel } from "../logic/aiConsistency.js";

/**
 * The wording shown on the page: the rule text `t`, replaced by the AI summary when it arrived, plus the
 * state of the "AI" chip and footer line. `ai` is null while pending, {j} when it arrived, {error} when it failed.
 */
export function reportText(t, ai, level) {
  let m = ai && ai.j ? mergeSummary(t, ai.j) : null;
  // The score sets the level; if the AI wording contradicts it, keep the rule wording instead.
  let clashed = false;
  if (m && level && contradictsLevel(level, m.headline, m.summary)) {
    m = null;
    clashed = true;
  }
  let aiCls = "ai",
    aiText = SUMMARY_PENDING_TEXT,
    aiTitle,
    by = SUMMARY_RULES_FOOTER;
  if (m) {
    aiCls = "ai done";
    aiText = m.statusText;
    by = m.footer;
  } else if (ai && ai.error !== undefined) {
    aiCls = "ai off";
    aiText = SUMMARY_OFF_TEXT;
    aiTitle = ai.error;
    by = summaryOffFooter(ai.error);
  }
  if (clashed) {
    aiCls = "ai off";
    aiText = "AI wording hidden: it disagreed with the score";
    by = "Summary wording: rule-based. The AI text was not shown because it contradicted the computed risk level. Scores and checks are computed by rules.";
  }
  return {
    headline: m ? m.headline : t.headline,
    summary: m ? m.summary : t.summary,
    toConfirm: m ? m.to_confirm : t.to_confirm,
    nextSteps: m ? m.next_steps : t.next_steps,
    aiCls,
    aiText,
    aiTitle,
    by,
  };
}
