// Pure (no React, no DOM) logic of the land report, ported from legacy/report.js.
// Everything here returns plain data / plain text. Markup (cards, tags, tables, icons, sketch) lives in the components.
// Barrel: every function / constant lives in its own file under ./logic/.
export { score } from "./logic/score.js";
export { RESTRICTED } from "./logic/RESTRICTED.js";
export { restrictedLabels } from "./logic/restrictedLabels.js";
export { years } from "./logic/years.js";
export { dmy } from "./logic/dmy.js";
export { kmTxt } from "./logic/kmTxt.js";
export { factsForAI } from "./logic/factsForAI.js";
export { ruleText } from "./logic/ruleText.js";
export { gvParse } from "./logic/gvParse.js";
export { gvFacts } from "./logic/gvFacts.js";
export { TRANSFER } from "./logic/TRANSFER.js";
export { nameKey } from "./logic/nameKey.js";
export { namesMatch } from "./logic/namesMatch.js";
export { ownership } from "./logic/ownership.js";
export { NEAR_ORDER } from "./logic/NEAR_ORDER.js";
export { FAC_RANK } from "./logic/FAC_RANK.js";
export { checklists } from "./logic/checklists.js";
export { reportId } from "./logic/reportId.js";
export { verdictClass } from "./logic/verdictClass.js";
export { ecSurveyMismatch } from "./logic/ecSurveyMismatch.js";
export { pattaSurveyMismatch } from "./logic/pattaSurveyMismatch.js";
export { barFill } from "./logic/barFill.js";
export { summaryRequest } from "./logic/summaryRequest.js";
export { summaryErrorMessage } from "./logic/summaryErrorMessage.js";
export { mergeSummary } from "./logic/mergeSummary.js";
export { SUMMARY_OFF_TEXT } from "./logic/SUMMARY_OFF_TEXT.js";
export { summaryOffFooter } from "./logic/summaryOffFooter.js";
export { SUMMARY_PENDING_TEXT } from "./logic/SUMMARY_PENDING_TEXT.js";
export { SUMMARY_RULES_FOOTER } from "./logic/SUMMARY_RULES_FOOTER.js";
