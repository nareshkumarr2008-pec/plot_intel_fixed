// Open the land report for the current plot (was LandReport.open()).
//   openReport()                                -> from the "Land report" tile: asks what to fetch first (runReport dialog)
//   openReport({ force: true })                 -> show the report now with what we have
//   openReport({ force: true, parcel, facts })  -> report from an uploaded document only (plot not on the map)
import { useStore } from "../store/useStore.js";

export function openReport(opts = {}) {
  const s = useStore.getState();
  const p = opts.parcel || s.parcel;
  if (!p) return alert("Click a plot on the map first.");
  // runReport fetches what is missing (EC + loans, then Patta ...) and comes back here with force
  if (!opts.force && !opts.parcel) return s.openDialog("runReport");
  s.setReport({ parcel: p, facts: opts.facts || s.getFacts(p) });
}
