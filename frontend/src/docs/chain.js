// The land-report run: EC and loans (captcha), TNGIS, guideline value, Waqf, then Patta, A-Register or TSLR (OTP),
// one dialog after another, then the report. The map checks come with the plot, so they need no step. For a report on
// several surveys the run goes through each step for every survey that still needs it.
//
// A dialog opened by the chain gets the prop `forReport: true`. When it has finished (or the user chose to
// continue) it calls advance(), which opens the next step or, at the end, the report.
import { useStore } from "../store/useStore.js";
import { openReport } from "../report/openReport.js";

/** Town plots use the TSLR instead of Patta + A-Register. Chennai is all urban; add other towns here. */
const URBAN_DISTRICTS = /chennai/i;
export const isUrban = (p) => URBAN_DISTRICTS.test(p?.district || "");

/** the EC for this plot is already fetched and loan-checked */
export const ecDone = (F, p) =>
  !!(
    F.ec &&
    F.loans &&
    (F.ec.source === "upload" || String(F.ec.survey).trim() === String(p.survey_no).trim())
  );

/** [name, site, what you type, ticked by default] for each step of the "what to fetch" dialog */
export const STEP_INFO = {
  ec: ["EC + loan check", "tnreginet.gov.in", "captcha", true],
  tngis: ["Patta + FMB + ULPIN (TNGIS GI Viewer)", "tngis.tn.gov.in", "login captcha once, no OTP", true],
  gv: ["Guideline value + registration cost", "tnreginet.gov.in (used if TNGIS has none)", "nothing to type", true],
  waqf: ["Waqf Board lands", "tnwb.tn.gov.in", "captcha", true],
  patta: ["Patta / Chitta (owner, extent)", "eservices", "OTP", false],
  areg: ["A-Register (temple / water body / poramboke)", "tngis.tn.gov.in", "login captcha once, no OTP", false],
  tslr: ["TSLR (town land record)", "eservices", "OTP", false],
};
export const RUN_KEY = "pc_report_steps";

/** the online steps offered for a plot, in run order */
export const offeredSteps = (p) =>
  isUrban(p) ? ["ec", "tngis", "gv", "tslr", "waqf"] : ["ec", "tngis", "gv", "patta", "areg", "waqf"];

/** whether step k already has its record in the facts F of plot p */
export function stepDone(k, F, p) {
  if (k === "ec") return ecDone(F, p);
  if (k === "tslr") return !!(F.tslr || (isUrban(p) && F.patta));
  if (k === "tngis") return !!F.tngis;
  if (k === "gv") return !!(F.guideline?.status === "success" || F.tngis?.guideline);
  if (k === "areg") return !!(F.areg || F.tngis?.land?.verdict);
  return !!F[k];
}

const villageKey = (p) => [p.district, p.taluk, p.village].map((x) => String(x || "").trim().toLowerCase()).join("|");

/**
 * The run for several surveys: each ticked step for every survey that still needs it, one step kind after another
 * (all ECs, then all TNGIS lookups, ...), as {k, id}. The EC is one search per village (a joint EC, one captcha):
 * {k: "ec", id, with: [ids of the other surveys searched with it]}. `factsOf(p)` gives a survey's facts.
 */
export function groupSteps(group, picked, factsOf) {
  const order = [...new Set(group.flatMap(offeredSteps))];
  return order.flatMap((k) => {
    if (!picked[k]) return [];
    const need = group.filter((p) => offeredSteps(p).includes(k) && !stepDone(k, factsOf(p), p));
    if (k !== "ec") return need.map((p) => ({ k, id: p.id }));
    const byVillage = new Map();
    for (const p of need) byVillage.set(villageKey(p), [...(byVillage.get(villageKey(p)) || []), p]);
    return [...byVillage.values()].map(([p, ...rest]) => (rest.length ? { k, id: p.id, with: rest.map((q) => q.id) } : { k, id: p.id }));
  });
}

/**
 * A joint EC that TNREGINET will not show (over 200 entries): replace the running step by one EC per survey and
 * open the first of them.
 */
export function splitJointEc() {
  const { chain, setChain } = useStore.getState();
  const cur = chain?.steps[chain.i];
  if (!cur?.with?.length) return;
  const each = [cur.id, ...cur.with].map((id) => ({ k: "ec", id }));
  setChain({ steps: [...chain.steps.slice(0, chain.i), ...each, ...chain.steps.slice(chain.i + 1)], i: chain.i - 1 });
  advance();
}

/** "Land report · step 2 of 4" for the title of a dialog opened by the chain */
export const stepLabel = (chain) =>
  chain ? `Land report · step ${chain.i + 1} of ${chain.steps.length}` : "Land report";

/**
 * begin a run over these steps: names (["ec", "tngis", "gv", "waqf", "patta", "areg", "tslr"]) for the selected plot,
 * or {k, id} for a survey of the group, which is shown in the panel before its step opens
 */
export function startChain(steps, { stay = false } = {}) {
  useStore.getState().setChain({ steps, i: -1, ...(stay && { stay: true }) });
  advance();
}

/**
 * open the next step, or at the end the report (a run started with `stay`, from the buyer report screen, just closes:
 * that screen already shows the new records)
 */
export function advance() {
  const s = useStore.getState();
  const chain = s.chain;
  const next = chain?.steps[chain.i + 1];
  if (!chain || !next) {
    s.setChain(null);
    s.closeDialog();
    if (!chain?.stay) openReport({ force: true });
    return;
  }
  s.setChain({ ...chain, i: chain.i + 1 });
  const step = typeof next === "string" ? next : next.k;
  if (typeof next !== "string") s.focusSurvey(next.id);
  const p = useStore.getState().parcel;
  if (step === "gv" && s.getFacts(p).tngis?.guideline) return advance(); // TNGIS already gave the value
  const props = { forReport: true };
  if (step === "gv") s.openDialog("guideline", props);
  else if (step === "patta") s.openDialog("eservices", { ...props, kind: "patta" });
  else if (step === "areg") s.openDialog("tngis", { ...props, recordKind: "areg" });
  else if (step === "ec" && next.with?.length) s.openDialog("ec", { ...props, joint: next.with });
  else s.openDialog(step, props);
}
