import { ownership } from "./ownership.js";
import { parentOnlyEntries } from "./ecMarks.js";

const MONTHS = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };

/** Time (ms) of an EC entry. EC dates come as dd/mm/yyyy, dd-mm-yyyy, dd.mm.yyyy, dd-Mon-yyyy or ISO; the
 * document number's year ("123/2005") is the fallback. null when neither can be read. */
export function entryTime(e) {
  const d = String(e.date || "").trim();
  let m = d.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/);
  if (m) return Date.UTC(+m[3], +m[2] - 1, +m[1]);
  m = d.match(/^(\d{1,2})[- ]([a-z]{3})[a-z]*[- ](\d{4})$/i);
  if (m && MONTHS[m[2].toLowerCase()] !== undefined) return Date.UTC(+m[3], MONTHS[m[2].toLowerCase()], +m[1]);
  m = d.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m) return Date.UTC(+m[1], +m[2] - 1, +m[3]);
  m = String(e.doc_no || "").match(/\/((?:19|20)\d{2})\b/);
  return m ? Date.UTC(+m[1], 0, 1) : null;
}

/**
 * Ownership chain from the EC transfers, per survey, oldest first: [{ survey, events: [{ ...entry, compared }] }].
 * `compared` marks the transfer the patta owner was compared with (ownership().last), so the timeline and the
 * owner check always point at the same document. Entries whose date cannot be read keep their EC order at the end.
 */
export function titleChain(f, o = ownership(f)) {
  const groups = new Map();
  o.transfers
    .map((e, i) => ({ e, i, t: entryTime(e) }))
    .sort((a, b) => (a.t ?? Infinity) - (b.t ?? Infinity) || a.i - b.i)
    .forEach(({ e, t }) => {
      const survey = e.survey || f.ec?.survey || "";
      if (!groups.has(survey)) groups.set(survey, []);
      groups.get(survey).push({ ...e, t, dated: t !== null, compared: e === o.last });
    });
  return [...groups].map(([survey, events]) => ({ survey, events }));
}

const YEAR_MS = 365.25 * 864e5;

/** "held about 6 years" between two dated transfers of a chain; "" when either date is not read */
export function heldFor(e, next) {
  if (e.t == null || next?.t == null || next.t < e.t) return "";
  const y = (next.t - e.t) / YEAR_MS;
  return y < 1 ? "held under a year" : `held about ${Math.round(y)} year${Math.round(y) === 1 ? "" : "s"}`;
}

/** "since 2015" for the latest owner of a chain, from the year of the transfer */
export const ownerSince = (e) => (e.t == null ? "" : `owner since ${new Date(e.t).getUTCFullYear()}`);

/** document numbers of the EC entries that name only a parent of the searched sub-division ("148" for 148/1) */
export function parentDocs(f) {
  const sub = String(f.ec?.subdiv || "").trim();
  if (!f.ec || !sub || sub === "-") return new Set();
  return new Set((parentOnlyEntries(f.loans?.entries, f.ec.survey, sub) || []).map((e) => e.doc_no));
}

/**
 * Every transfer of a report on several surveys in one timeline, oldest first: [{ ...entry, labels: ["148/1", ...] }].
 * A document in more than one survey's EC (a joint EC, or a deed for the whole block) appears once, with each survey.
 */
export function combinedChain(members) {
  const byDoc = new Map(),
    out = [];
  for (const m of members)
    for (const e of titleChain(m.f).flatMap((g) => g.events)) {
      const key = e.doc_no ? `${e.doc_no}|${e.date || ""}` : null;
      const seen = key && byDoc.get(key);
      if (seen) {
        if (!seen.labels.includes(m.label)) seen.labels.push(m.label);
        continue;
      }
      const item = { ...e, compared: false, labels: [m.label] };
      if (key) byDoc.set(key, item);
      out.push(item);
    }
  return out.map((e, i) => ({ e, i })).sort((a, b) => (a.e.t ?? Infinity) - (b.e.t ?? Infinity) || a.i - b.i).map((x) => x.e);
}
