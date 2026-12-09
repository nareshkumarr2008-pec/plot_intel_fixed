// Pure helpers for the TNRERA & CMDA approval search dialog (ported from land-record-checker).
import { TONE } from "../lib/status.js";

const ALLOWED_HOSTS = new Set(["rera.tn.gov.in", "www.cmdachennai.gov.in", "cmdachennai.gov.in"]);
const PERMIT_RE = /(?:CMDA\/PP\/[^\s,;)]+|OL-\d+)/gi;

export const normalize = (value) =>
  String(value || "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, "");

export function filterRecords(records, { authority, query = "", kind = "", year = "" }) {
  const terms = String(query || "")
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);
  const compact = normalize(query);
  return (records || []).filter((r) => {
    if (r.authority !== authority || (kind && r.kind !== kind) || (year && r.year !== year)) return false;
    if (!terms.length) return true;
    if (compact && (normalize(r.number).includes(compact) || normalize(r.permit).includes(compact))) return true;
    const text = [r.number, r.permit, r.title, r.promoter, r.details, r.approval].join(" ").toLowerCase();
    return terms.every((t) => text.includes(t));
  });
}

export function csvCell(value) {
  let s = String(value ?? "");
  if (/^[\s]*[=+@-]/.test(s)) s = "'" + s;
  return '"' + s.replaceAll('"', '""') + '"';
}

export function toCSV(records) {
  const fields = [
    "authority",
    "number",
    "permit",
    "title",
    "kind",
    "date",
    "year",
    "promoter",
    "details",
    "approval",
    "completion",
    "status",
    "sourceUrl",
    "fetchedAt",
  ];
  return (
    "\ufeff" +
    [fields.map(csvCell).join(","), ...(records || []).map((r) => fields.map((k) => csvCell(r[k])).join(","))].join(
      "\r\n",
    )
  );
}

export function safeRegistryUrl(url) {
  try {
    const u = new URL(String(url || ""));
    return /^https?:$/.test(u.protocol) && ALLOWED_HOSTS.has(u.hostname) ? u.href : null;
  } catch {
    return null;
  }
}

export function extractCmdaRefs(facts) {
  const rera = facts?.rera;
  const pool = [rera?.selected?.approval, ...(rera?.preview || []).map((x) => x.approval)].filter(Boolean).join(" ");
  return [...new Set((pool.match(PERMIT_RE) || []).map((s) => s.trim()))].slice(0, 6);
}

export function cleanPlace(value) {
  return String(value || "")
    .replace(/\s*\([^)]*\)/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function defaultQuery(authority, p) {
  return authority === "CMDA" ? "" : cleanPlace(p?.village);
}

export function parcelChips(authority, p, facts) {
  if (authority === "CMDA") {
    return extractCmdaRefs(facts).map((ref) => ({ label: `Permit ${ref}`, query: ref }));
  }
  const chips = [];
  const v = cleanPlace(p?.village);
  const d = cleanPlace(p?.district);
  if (v) chips.push({ label: `Village: ${v}`, query: v });
  if (v && p?.survey_no) chips.push({ label: `Village + Survey: ${v} ${p.survey_no}`, query: `${v} ${p.survey_no}` });
  if (d && d !== v) chips.push({ label: `District: ${d}`, query: d });
  return chips;
}

export function reraCmdaFact(authority, { query = "", total = 0, selected = null, items = [] } = {}) {
  const status = selected ? "matched" : total > 0 ? "check" : "no_match";
  return {
    when: new Date().toISOString(),
    authority,
    query: String(query || "").trim(),
    total: Number(total) || 0,
    status,
    selected: selected || null,
    preview: (items || []).slice(0, 5).map((r) => ({ number: r.number, title: r.title, approval: r.approval || "" })),
  };
}

export function authorityTile(fact, baseLabel, shortName) {
  if (!fact) return { tone: "", text: baseLabel };
  if (fact.status === "matched" || fact.selected) return { tone: TONE.clear, text: `${shortName} matched` };
  if (fact.total > 0) return { tone: TONE.confirm, text: `${shortName}: ${fact.total} match${fact.total > 1 ? "es" : ""}` };
  return { tone: TONE.confirm, text: `${shortName}: no match` };
}
