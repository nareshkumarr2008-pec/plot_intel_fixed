// The buyer report groups the checks into four questions a buyer asks, and says which record ("one more step") would
// finish each check that is not done yet. Pure data: the components in check/ draw it.
import { NOT_CHECKED, ADVERSE, CONFIRM, CLEAR } from "./checkStatus.js";

export const BUYER_SECTIONS = [
  {
    id: "ownership",
    title: "Ownership",
    checks: ["patta", "owner_match", "classification", "wet_land", "waqf", "fmb", "boundary"],
  },
  {
    id: "loans",
    title: "Loans and court cases",
    checks: ["encumbrance", "ec_coverage", "ec_offices", "stamp_47a", "parent_only", "ecourts"],
  },
  {
    id: "build",
    title: "What you can build",
    checks: [
      "approvals",
      "road",
      "acquisition",
      "ht_line",
      "reserve_forest",
      "sanctuary",
      "eco_zone",
      "haca",
      "sipcot",
      "asi_monument",
      "ramsar",
      "railway",
      "aerodrome",
      "defence",
      "guideline",
    ],
  },
  {
    id: "risks",
    title: "Location risks",
    checks: ["water", "flood_zone", "burial", "quarry", "nuisance", "tasmac", "groundwater", "soil", "nearby", "facilities"],
  },
];

/** The record each check needs -> the step that fetches it (a docs/chain.js step, or "ecourts"). */
const STEP_OF_RECORD = { ec: "ec", patta: "patta", areg: "areg", fmb: "tngis", waqf: "waqf", guideline: "gv", tngis: "tngis", ecourts: "ecourts" };

/** Town plots (docs/chain.js isUrban) use the TSLR instead of Patta and A-Register. */
export function stepFor(check, urban = false) {
  const k = STEP_OF_RECORD[check.record];
  if (!k) return null;
  if (urban && (k === "patta" || k === "areg")) return "tslr";
  return k;
}

/** What each step is, why a buyer wants it, where it comes from and what the person has to type. */
export const STEP_TEXT = {
  ec: {
    title: "Loans and sales (EC)",
    why: "Lists every sale and loan registered on this survey number, so you can see open loans and who sold to whom.",
    needs: "From tnreginet.gov.in. Needs a captcha.",
  },
  tngis: {
    title: "Patta and FMB sketch (TNGIS)",
    why: "Shows the owner on the government record and the measured sketch of the plot.",
    needs: "From tngis.tn.gov.in. Needs a captcha once.",
  },
  gv: {
    title: "Guideline value",
    why: "The government's minimum value for this land, used for stamp duty and registration fees.",
    needs: "From tnreginet.gov.in. Nothing to type.",
  },
  waqf: {
    title: "Waqf Board list",
    why: "Shows whether this survey is listed as Waqf land, which cannot be sold privately.",
    needs: "From tnwb.tn.gov.in. Needs a captcha.",
  },
  patta: {
    title: "Patta (owner and extent)",
    why: "The government record of who owns the land and how big it is.",
    needs: "From eservices.tn.gov.in. Needs an OTP.",
  },
  areg: {
    title: "Land type (A-Register)",
    why: "Shows whether the government lists this as temple, water-body or poramboke land.",
    needs: "From eservices.tn.gov.in. Needs an OTP.",
  },
  tslr: {
    title: "Town land record (TSLR)",
    why: "The land register for town plots: the owner and the land type.",
    needs: "From eservices.tn.gov.in. Needs an OTP.",
  },
  ecourts: {
    title: "Court cases (eCourts)",
    why: "Searches the courts for pending cases in the owners' names.",
    needs: "From services.ecourts.gov.in. Needs the owners' names.",
  },
};

/** the steps of "Get all records", in this order (eCourts is left out: it needs names, typed by the person) */
export const ALL_RECORD_STEPS = ["ec", "tngis", "gv", "waqf", "patta", "areg", "tslr"];

/** worst first inside a section, then report order */
const RANK = { [ADVERSE]: 0, [CONFIRM]: 1, [CLEAR]: 2, [NOT_CHECKED]: 3 };

/**
 * The four sections, each as
 *   rows:   the Problem and Check rows, worst first, always shown
 *   steps:  the records not fetched yet, each offered once (in the first section that needs it) as a "One more step"
 *           card; the grey rows those records would fill are not listed, the card stands for them
 *   folded: the Clear rows, then Not checked rows no record can fill (a map layer without data), behind one line
 * Checks no section names go to "Location risks", so a new check is never lost.
 */
export function buyerSections(checks, { urban = false } = {}) {
  const placed = new Set(BUYER_SECTIONS.flatMap((s) => s.checks));
  const offered = new Set();
  return BUYER_SECTIONS.map((s, si) => {
    const own = checks.filter((c) => s.checks.includes(c.id) || (si === BUYER_SECTIONS.length - 1 && !placed.has(c.id)));
    const sorted = own
      .map((c, at) => ({ c, at }))
      .sort((a, b) => (RANK[a.c.status] ?? 3) - (RANK[b.c.status] ?? 3) || a.at - b.at)
      .map(({ c }) => c);
    const rows = sorted.filter((c) => c.status === ADVERSE || c.status === CONFIRM);
    const steps = [];
    const folded = sorted.filter((c) => c.status === CLEAR);
    for (const c of sorted) {
      if (c.status !== NOT_CHECKED) continue;
      const k = stepFor(c, urban);
      if (!k) {
        folded.push(c);
        continue;
      }
      if (offered.has(k)) continue;
      offered.add(k);
      steps.push(k);
    }
    return { id: s.id, title: s.title, rows, steps, folded };
  });
}

/** the folded line: "18 checks clear", "18 checks clear, 3 not checked", "3 not checked" ("" when nothing is folded) */
export function foldedText(folded) {
  const clear = folded.filter((c) => c.status === CLEAR).length;
  const open = folded.length - clear;
  const parts = [];
  if (clear) parts.push(`${clear} ${clear === 1 ? "check" : "checks"} clear`);
  if (open) parts.push(`${open} not checked`);
  return parts.join(", ");
}

/** "Before you pay": the actions of the issues first, then of the key checks not done, without repeats */
export function beforeYouPay(lists, checks, max = 8) {
  const keyMissing = checks.filter((c) => c.key && c.status === NOT_CHECKED);
  const seen = new Set();
  const out = [];
  const problems = lists.issues.filter((c) => c.status === ADVERSE);
  const rest = lists.issues.filter((c) => c.status !== ADVERSE);
  for (const c of [...problems, ...keyMissing, ...rest]) {
    const a = (c.action || "").trim();
    if (!a || seen.has(a)) continue;
    seen.add(a);
    out.push({ id: c.id, text: a });
    if (out.length >= max) break;
  }
  return out;
}

/** The record steps that would finish the key checks still open, in ALL_RECORD_STEPS order. */
export function finishingSteps(checks, urban = false) {
  const need = new Set(checks.filter((c) => c.key && c.status !== CLEAR).map((c) => stepFor(c, urban)));
  return ALL_RECORD_STEPS.filter((k) => need.has(k));
}

/** The glossary word that explains each check, for the one-line "what is this" under a finding. */
export const CHECK_TERM = {
  patta: "Patta",
  owner_match: "Patta",
  classification: "A-Register",
  wet_land: "Nanjai",
  waqf: "Waqf land",
  fmb: "FMB",
  encumbrance: "EC",
  ec_coverage: "EC",
  guideline: "Guideline value",
  approvals: "Approved layout",
};
