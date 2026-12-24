// Pieces every document dialog uses.
import { useContext } from "react";
import { api, UNAVAILABLE } from "../lib/api.js";
import { toList } from "../lib/names.js";
import { useStore } from "../store/useStore.js";
import { openReport } from "../report/openReport.js";
import { InlineModalContext } from "./Modal.jsx";

/** "Prepare land report": closes the dialog (stopping any run) and opens the report */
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

/** "From map: Village, Taluk taluk, District · Survey 12/3" (hidden inline where QuickParcelFinder already shows Active plot) */
export function ParcelLine({ p }) {
  const inline = useContext(InlineModalContext);
  if (inline || !p) return null;
  return (
    <div className="dparcel">
      From map: <b>{p.village}</b>, {p.taluk} taluk, {p.district} · Survey <b>{p.survey_no}</b>
      {p.subdiv ? "/" + p.subdiv : ""}
    </div>
  );
}

/**
 * Banner of a dialog opened by the land-report run: the step, what the person has to do, and a skip link.
 * The skip link stays a link so it works while the dialog is busy (a busy dialog disables its buttons).
 */
export function RunBanner({ label, id = "xSkip", skipText = "Skip this step", onSkip, children }) {
  return (
    <div className="rprun">
      <b>{label}</b> {children}{" "}
      <a
        href="#"
        id={id}
        role="button"
        onClick={(ev) => {
          ev.preventDefault();
          onSkip(ev);
        }}
      >
        {skipText}
      </a>
    </div>
  );
}

/**
 * <select> over a toList() list. `value` is the index into `list` as a string ("" = none); `auto` marks a value
 * that was filled in automatically.
 */
export function ListSelect({ list, value, onChange, auto = false, ...rest }) {
  return (
    <select {...rest} className={auto ? "auto" : undefined} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Select</option>
      {(list || []).map((o, i) => (
        <option key={o.value + ":" + i} value={String(i)}>
          {o.label}
        </option>
      ))}
    </select>
  );
}
/** the list item a ListSelect value points at */
export const picked = (list, value) => (list || [])[value] || null;

const hierCache = {};
/** fetcher hierarchy lists (district > taluk > village, zone > district > SRO), fetched once per kind */
export const hierarchy = async (kind) => (hierCache[kind] ??= toList(await api(`/api/docs/${kind}/hierarchy`)));

/** throws "This service isn't available right now…" when the document service does not answer */
export async function checkFetcher() {
  const s = await api("/api/docs/status").catch(() => ({ reachable: false }));
  if (!s.reachable) throw new Error(UNAVAILABLE);
}

export { subFor, rememberSub } from "../lib/subdiv.js";
