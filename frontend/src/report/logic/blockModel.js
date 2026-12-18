// The land report for several adjoining surveys (a "block"). Each survey keeps its own model (reportModel.js); the
// block adds two checks of its own (owners, one block on the map) and reads everything else from the surveys:
//   - record checks (EC, patta, owner, A-Register, Waqf, court cases, FMB, boundary, guideline value) stay per survey,
//     renamed "… , S.No. 148/1"; the EC checks of surveys searched in one joint EC appear once for all of them;
//   - site checks (read from the map around the plot) are shown once, from the survey with the worst result;
//   - each score part takes the survey with the most points, so one risky survey cannot hide behind the others;
//   - hard stops and the verdict run on the combined checks, with the same rules as a one-survey report.
import { fmtIN as fmt } from "../../lib/format.js";
import { buildModel } from "./reportModel.js";
import { ADVERSE, CONFIRM, CLEAR, NOT_CHECKED, CRITICAL, MODERATE, MINOR } from "./checkStatus.js";
import { levelFor } from "./score.js";
import { hardStops } from "./hardStops.js";
import { verdict } from "./verdict.js";
import { checklists } from "./checklists.js";
import { freshness, notCovered } from "./checks.js";
import { reportId } from "./reportId.js";
import { areaUnits, recordsLabel } from "./plot.js";
import { blockLayout } from "./blockLayout.js";
import { nameKey } from "./nameKey.js";
import { factsForAI } from "./factsForAI.js";

/** checks read from the map around the plot: shown once for the block, from the survey with the worst result */
export const SITE_CHECKS = [
  "road",
  "acquisition",
  "ht_line",
  "water",
  "burial",
  "flood_zone",
  "railway",
  "aerodrome",
  "quarry",
  "defence",
  "reserve_forest",
  "sanctuary",
  "eco_zone",
  "haca",
  "sipcot",
  "asi_monument",
  "ramsar",
  "nuisance",
  "tasmac",
  "groundwater",
  "soil",
  "nearby",
  "facilities",
];

/** "a", "a and b", "a, b and c" */
export const andList = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

const SEV = { [CRITICAL]: 3, [MODERATE]: 2, [MINOR]: 1 };
/** how bad a result is: an issue, then a point to confirm, then not checked, then clear */
const rank = (c) =>
  c.status === ADVERSE ? 10 + (SEV[c.severity] || 0) : c.status === CONFIRM ? 5 + (SEV[c.severity] || 0) : c.status === NOT_CHECKED ? 2 : 1;

const words = (s) => nameKey(s).split(" ").filter((w) => w.length > 2);
/** the same owner: equal names, or every word of the shorter name in the longer (stricter than the EC match) */
export function sameOwner(a, b) {
  const [x, y] = [words(a), words(b)].sort((p, q) => p.length - q.length);
  return x.length > 0 && x.every((w) => y.includes(w));
}

const latest = (xs) => xs.filter(Boolean).sort().pop() || null;

function blockCheck(def) {
  return { severity: null, floor: null, key: false, deny: null, data: {}, action: "", factFinding: def.finding, ...def, base: def.id };
}

function ownersCheck(members) {
  const owners = members.map((m) => ({ label: m.label, name: m.f.patta?.fields?.["Owner(s)"] || "" }));
  const missing = owners.filter((o) => !o.name);
  const base = {
    id: "block_owners",
    label: "Owners of the surveys",
    source: "Patta of each survey",
    record: "patta",
    checkedAt: latest(members.map((m) => m.f.patta?.when)),
  };
  if (missing.length)
    return blockCheck({
      ...base,
      status: NOT_CHECKED,
      finding: `Patta not read for ${andList(missing.map((o) => "S.No. " + o.label))}, so the owners could not be compared`,
      badge: "Not checked",
      action: "Fetch the patta of every survey to see who holds each one.",
    });
  const distinct = owners.reduce((d, o) => (d.some((x) => sameOwner(x.name, o.name)) ? d : [...d, o]), []);
  if (distinct.length === 1)
    return blockCheck({
      ...base,
      status: CLEAR,
      finding: `One owner on every patta (${owners[0].name})`,
      factFinding: "One owner on every patta",
      badge: "One owner",
    });
  return blockCheck({
    ...base,
    status: CONFIRM,
    severity: MODERATE,
    finding: `${distinct.length} different owners: ${owners.map((o) => `S.No. ${o.label} ${o.name}`).join("; ")}`,
    factFinding: `${distinct.length} different owners hold the ${members.length} surveys`,
    badge: `${distinct.length} owners`,
    action:
      "Every owner must sign the sale, each conveying the survey on their own patta, by separate deeds or as parties to one deed. Check each owner's title on its own.",
    data: { owners: distinct.length },
  });
}

function layoutCheck(members, now) {
  const L = blockLayout(members.map((m) => m.p));
  const base = { id: "block_layout", label: "Surveys form one block", source: "TNGIS digital cadastral map", record: "map", checkedAt: now.toISOString() };
  if (!L.mapped)
    return blockCheck({
      ...base,
      status: NOT_CHECKED,
      finding: "A survey is not on the map, so the block could not be checked",
      badge: "Not checked",
      action: "Check on the FMB sketches that the surveys adjoin.",
    });
  const many = L.villages.length > 1 ? `the surveys are in ${L.villages.length} villages (${andList(L.villages)})` : "";
  if (L.apart.length) {
    const apart = andList(L.apart.map((p) => "S.No. " + members.find((m) => m.p === p).label));
    return blockCheck({
      ...base,
      status: CONFIRM,
      severity: MODERATE,
      finding: `${apart} ${L.apart.length > 1 ? "do" : "does"} not touch the other surveys on the map${many ? "; " + many : ""}`,
      badge: "Not one block",
      action:
        "Check on the FMB sketches and on site that the land is one block. Land between the surveys belongs to someone else, so confirm how each part is reached.",
      data: { apart: L.apart.length },
    });
  }
  if (many)
    return blockCheck({
      ...base,
      status: CONFIRM,
      severity: MINOR,
      finding: `The surveys adjoin, but ${many}`,
      badge: "Two villages",
      action: "Each village has its own records and may have its own Sub-Registrar office; check the records of each.",
    });
  return blockCheck({ ...base, status: CLEAR, finding: `The ${members.length} surveys form one block on the map`, badge: "One block" });
}

/** a survey's record check, renamed for the block */
const forSurvey = (c, m, i) => ({
  ...c,
  base: c.id,
  id: `${c.id}@${i}`,
  label: `${c.label}, S.No. ${m.label}`,
  finding: `S.No. ${m.label}: ${c.finding}`,
  factFinding: `S.No. ${m.label}: ${c.factFinding}`,
  survey: m.label,
});

/** checks read from the EC: one check for the surveys a joint EC covers (the same loans would count once per survey) */
export const EC_CHECKS = ["encumbrance", "ec_coverage", "ec_offices", "stamp_47a"];
const EC_SOURCE = "Encumbrance certificate";

/**
 * For each survey, the joint EC it shares with other surveys of the report, or null: {lead (index of the survey whose
 * EC check is shown), labels (the surveys it covers)}. Surveys share an EC when their facts carry the same joint_id.
 */
export function ecShares(members) {
  const by = new Map();
  members.forEach((m, i) => {
    const id = m.f.ec?.joint_id;
    if (id) by.set(id, [...(by.get(id) || []), i]);
  });
  return members.map((m) => {
    const idx = by.get(m.f.ec?.joint_id);
    return idx?.length > 1 ? { lead: idx[0], labels: idx.map((j) => members[j].label) } : null;
  });
}

/** an EC check shown once for the surveys of a joint EC */
const forShared = (c, share, i) => {
  const who = `S.No. ${andList(share.labels)}`;
  return {
    ...c,
    base: c.id,
    id: `${c.id}@${i}`,
    label: `${c.label}, ${who}`,
    finding: `${who} (one EC): ${c.finding}`,
    factFinding: `${who} (one EC): ${c.factFinding}`,
    survey: share.labels.join(", "),
    shared: share.labels,
  };
};

/** a survey's record checks for the block: an EC check of a joint EC only once, at its lead survey */
function recordChecks(m, i, share) {
  return m.model.checks
    .filter((c) => !SITE_CHECKS.includes(c.id))
    .flatMap((c) => {
      if (!share || !EC_CHECKS.includes(c.id)) return [forSurvey(c, m, i)];
      return share.lead === i ? [forShared(c, share, i)] : [];
    });
}

/** a site check from the survey with the worst result; `bySurvey` keeps every survey's result for the card */
function siteCheck(id, members) {
  const list = members.map((m, i) => ({ c: m.model.C[id], i })).filter((x) => x.c);
  if (!list.length) return null;
  const top = list.reduce((a, b) => (rank(b.c) > rank(a.c) ? b : a));
  const m = members[top.i];
  return {
    ...top.c,
    base: id,
    finding: `S.No. ${m.label}: ${top.c.finding}`,
    factFinding: `S.No. ${m.label}: ${top.c.factFinding}`,
    survey: m.label,
    from: top.i,
    bySurvey: list.map((x) => ({ label: members[x.i].label, c: x.c })),
  };
}

/** each score part from the survey with the most points */
function blockScore(members, checks) {
  const cats = members[0].model.sc.cats.map((_, k) => {
    const w = members.reduce((a, m) => (m.model.sc.cats[k].pts > a.model.sc.cats[k].pts ? m : a));
    const c = w.model.sc.cats[k];
    return { ...c, note: `S.No. ${w.label}: ${c.note}`, done: members.every((m) => m.model.sc.cats[k].done) };
  });
  const total = cats.reduce((a, c) => a + c.pts, 0);
  const stops = hardStops(checks);
  const { baseLevel, level } = levelFor(total, stops);
  const checksDone = cats.filter((c) => c.done).length;
  return {
    cats,
    total,
    level,
    baseLevel,
    hardStops: stops,
    checksDone,
    checksTotal: cats.length,
    incomplete: checksDone < cats.length,
    checks,
    verdict: verdict(checks, level, stops),
    block: true,
  };
}

/** one step per wording; a step that only some surveys need names them, "this survey" becomes "each survey" */
function mergeSteps(members) {
  const by = new Map();
  members.forEach((m) => m.model.rules.next_steps.forEach((s) => by.set(s, [...(by.get(s) || []), m.label])));
  return [...by].map(([s, labels]) =>
    labels.length === members.length ? s.replace(/\bthis survey\b/g, "each survey") : `S.No. ${andList(labels)}: ${s}`,
  );
}

/** a survey's points to confirm: those from a joint EC once, at its lead survey, naming every survey it covers */
function surveyToConfirm(m, i, share) {
  const items = m.model.rules.to_confirm;
  if (!share) return items.map((t) => ({ ...t, title: `S.No. ${m.label}: ${t.title}` }));
  return items
    .filter((t) => t.source !== EC_SOURCE || share.lead === i)
    .map((t) => ({ ...t, title: `S.No. ${t.source === EC_SOURCE ? andList(share.labels) : m.label}: ${t.title}` }));
}

function blockRules(members, sc, own, area, shares) {
  const villages = [...new Set(members.map((m) => m.p.village).filter(Boolean))];
  const head = `This report covers ${members.length} surveys in ${andList(villages)} village${villages.length > 1 ? "s" : ""}: ${andList(members.map((m) => "S.No. " + m.label))}, about ${fmt(area.sqft)} sq ft (${area.acres.toFixed(2)} acre) in all as drawn on the TNGIS map.`;
  const flagged = own.filter((c) => c.severity);
  return {
    headline: sc.verdict.label,
    summary: [head, ...own.map((c) => c.finding + "."), ...members.map((m) => m.model.rules.summary)].join(" "),
    to_confirm: [
      ...flagged.map((c) => ({ title: c.finding, detail: c.action, source: c.source })),
      ...members.flatMap((m, i) => surveyToConfirm(m, i, shares[i])),
    ],
    next_steps: [...flagged.map((c) => c.action), ...mergeSteps(members)],
    written_by: "",
  };
}

let last = null;

/**
 * The model of a report on several surveys. `group`: [{ parcel, facts }], the first survey leading the title.
 * Same shape as reportModel() (f, checks, sc, lists, rules, fresh, rid) plus members, own (the block's checks), site
 * (the site checks by id) and area. The last result is kept, like reportModel().
 */
export function blockModel(group, now) {
  if (last && last.group === group && last.now === now) return last.model;
  const members = group.map(({ parcel: p, facts }) => {
    const model = buildModel(p, facts, now);
    return { p, f: model.f, model, label: recordsLabel(p, model.f) };
  });
  const own = [ownersCheck(members), layoutCheck(members, now)];
  const site = Object.fromEntries(SITE_CHECKS.map((id) => [id, siteCheck(id, members)]).filter(([, c]) => c));
  const shares = ecShares(members);
  const records = members.flatMap((m, i) => recordChecks(m, i, shares[i]));
  const checks = [...own, ...records, ...Object.values(site)];
  const sc = blockScore(members, checks);
  const area = areaUnits({ area_sqm: members.reduce((a, m) => a + (m.p.area_sqm || 0), 0) });
  const model = {
    block: true,
    f: members[0].f,
    members,
    own,
    site,
    shares,
    area,
    checks,
    sc,
    lists: checklists(checks),
    rules: blockRules(members, sc, own, area, shares),
    fresh: freshness(checks),
    rid: reportId(members[0].p, now),
  };
  last = { group, now, model };
  return model;
}

/** "Surveys 148/1, 148/2 and 146/2, Padappai" */
export const blockTitle = (model) =>
  `Surveys ${andList(model.members.map((m) => m.label))}, ${andList([...new Set(model.members.map((m) => m.p.village))])}`;

/** facts of each survey that the block summary needs; the site facts travel once, in the combined checks */
const SURVEY_FACTS = ["plot", "encumbrance_certificate", "patta", "fmb_sketch", "a_register", "waqf", "ownership", "guideline_value"];

/** Body of POST /api/docs/report/summary for a block. Like summaryRequest(), it carries no owner names. */
export function blockSummaryRequest(model) {
  const { members, sc, own, area } = model;
  return {
    facts: {
      report_covers: `${members.length} adjoining surveys reported together as one block of land`,
      block: {
        surveys: members.map((m) => m.label),
        villages: [...new Set(members.map((m) => m.p.village))],
        total_area_sq_ft: Math.round(area.sqft),
        total_area_acres: +area.acres.toFixed(2),
        checks: own.map(({ label, status, factFinding }) => ({ label, status, finding: factFinding })),
      },
      surveys: members.map((m) => {
        const all = factsForAI(m.p, m.f, m.model.sc);
        const joint = m.f.ec?.joint;
        return {
          survey: m.label,
          ...Object.fromEntries(SURVEY_FACTS.map((k) => [k, all[k]])),
          ...(joint?.length > 1 ? { ec_is_one_joint_ec_for_surveys: joint } : {}),
        };
      }),
      not_checked_by_this_tool: [
        ...sc.checks.filter((c) => c.status === NOT_CHECKED).map((c) => c.label),
        ...notCovered(sc.checks).map((n) => n.label),
      ],
      checks: sc.checks.map(({ label, status, severity, factFinding }) => ({ label, status, severity, finding: factFinding })),
      verdict: { label: sc.verdict.label, reasons: sc.verdict.factReasons },
      risk_score: {
        total: sc.total,
        level: sc.level,
        rule: "each score part takes the survey with the most points",
        parts: sc.cats.map((c) => `${c.name} ${c.pts}/${c.max} (${c.note})`),
      },
    },
  };
}
