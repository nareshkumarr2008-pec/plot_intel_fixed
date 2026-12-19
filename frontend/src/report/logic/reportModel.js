import { resolveChecks, byId, freshness } from "./checks.js";
import { score } from "./score.js";
import { checklists } from "./checklists.js";
import { ruleText } from "./ruleText.js";
import { reportId } from "./reportId.js";

export const REPORT_HIDDEN_CHECK_IDS = new Set([
  "ec_offices",
  "wet_land",
  "acquisition",
  "flood_zone",
  "defence",
  "reserve_forest",
  "sanctuary",
  "eco_zone",
  "haca",
  "sipcot",
  "asi_monument",
  "ramsar",
  "facilities",
]);

export const NO_FACTS = Object.freeze({});

let last = null;

/**
 * Everything the report derives from one plot, its facts and the time it was opened. The last result is kept,
 * so the modal (summary request) and the page (every section) share one resolution of the checks.
 */
export function reportModel(p, facts, now) {
  const f = facts || NO_FACTS;
  if (last && last.p === p && last.f === f && last.now === now) return last.model;
  const model = buildModel(p, f, now);
  last = { p, f, now, model };
  return model;
}

/** reportModel() without keeping the result (the multi-survey report builds one per survey) */
export function buildModel(p, facts, now) {
  const f = facts || NO_FACTS;
  const checks = resolveChecks(p, f, now).filter((c) => !REPORT_HIDDEN_CHECK_IDS.has(c.id));
  const sc = score(p, f, checks);
  const model = {
    f,
    checks,
    C: byId(checks),
    sc,
    lists: checklists(checks),
    rules: ruleText(p, f, sc),
    fresh: freshness(checks),
    rid: reportId(p, now),
  };
  return model;
}
