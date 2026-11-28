// openReport()                               asks what to fetch first (the runReport dialog)
// openReport({ force: true })                shows the report now with the facts already fetched
// openReport({ force: true, parcel, facts }) reports on an uploaded document only (plot not on the map)
import { useStore } from "../store/useStore.js";

export function openReport(opts = {}) {
  const s = useStore.getState();
  const p = opts.parcel || s.parcel;
  if (!p) return alert("Click a plot on the map first.");
  if (!opts.force && !opts.parcel) return s.openDialog("runReport");
  s.setReport({ parcel: p, facts: opts.facts || s.getFacts(p) });
}
