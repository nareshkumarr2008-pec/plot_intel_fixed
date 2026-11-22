// Small pieces every document dialog uses (were helpers inside docs.js).
import { api } from "../lib/api.js";
import { toList } from "../lib/names.js";
import { useStore } from "../store/useStore.js";
import { openReport } from "../report/openReport.js";

/** "Prepare land report" button (legacy reportBtn / Docs.openReport): closes the dialog (stopping any chain), opens the report. */
export function ReportButton() {
  return (
    <button
      type="button"
      className="dbtn"
      onClick={() => {
        useStore.getState().closeDialog({ byUser: true });
        openReport({ force: true });
      }}
    >
      Prepare land report
    </button>
  );
}

/** "From map: Village, Taluk taluk, District · Survey 12/3" (legacy parcelLine) */
export function ParcelLine({ p }) {
  return (
    <div className="dparcel">
      From map: <b>{p.village}</b>, {p.taluk} taluk, {p.district} · Survey <b>{p.survey_no}</b>
      {p.subdiv ? "/" + p.subdiv : ""}
    </div>
  );
}

/**
 * <select> over a toList() list. `value` is the INDEX into `list` as a string ("" = none), like the legacy
 * <option value="i">. `auto` marks a value that was filled in automatically (class "auto").
 */
export function ListSelect({ list, value, onChange, auto = false, ...rest }) {
  return (
    <select {...rest} className={auto ? "auto" : undefined} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">— select —</option>
      {(list || []).map((o, i) => (
        <option key={o.value + ":" + i} value={String(i)}>
          {o.label}
        </option>
      ))}
    </select>
  );
}
/** the list item a ListSelect value points at (legacy picked(sel)) */
export const picked = (list, value) => (list || [])[value] || null;

// ---- fetcher hierarchy lists (district -> taluk -> village, zone -> district -> SRO), cached per kind
const hierCache = {};
export const hierarchy = async (kind) =>
  (hierCache[kind] ??= toList(await api(`/api/docs/${kind}/hierarchy`)));

/** throws a readable error when the document fetcher (port 8001) is not running */
export async function checkFetcher() {
  const s = await api("/api/docs/status").catch(() => ({ reachable: false }));
  if (!s.reachable)
    throw new Error(
      `Document fetcher not reachable (${s.fetcher_url || "FETCHER_URL"}). Start it — or run backend/tools/mock_fetcher.py for a test.`,
    );
}

// The map often has no sub-division; once a step finds it (picked from eservices' list or typed), reuse it.
/** sub-division to use for this plot: the one remembered from an earlier step, else the map's */
export const subFor = (p) => (p && useStore.getState().getFacts(p).subdiv_used) || p?.subdiv || "";
export const rememberSub = (p, v) => {
  v = String(v || "").trim();
  if (p && v && v !== "-") useStore.getState().setFact(p, "subdiv_used", v);
};
