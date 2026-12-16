// openReport()                               asks what to fetch first (the runReport dialog)
// openReport({ force: true })                shows the report now with the facts already fetched (of every survey
//                                            of the group, when several surveys are in the report)
// openReport({ force: true, parcel, facts }) reports on an uploaded document only (plot not on the map)
import { useStore } from "../store/useStore.js";

export function openReport(opts = {}) {
  const s = useStore.getState();
  const p = opts.parcel || s.parcel;
  if (!p) return alert("Click a plot on the map first.");
  if (!opts.force && !opts.parcel) return s.openDialog("runReport");
  const g = opts.parcel ? [] : s.group;
  if (g.length > 1)
    return s.setReport({ parcel: g[0], facts: s.getFacts(g[0]), group: g.map((q) => ({ parcel: q, facts: s.getFacts(q) })) });
  s.setReport({ parcel: p, facts: opts.facts || s.getFacts(p) });
}
