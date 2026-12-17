// Up to three check results in a row, worst first: "No open loans · Patta matches seller · DTCP approved", or
// "Not checked yet" when there is nothing to show. Used in the report header (and, on the website, on listing cards
// and listing pages with the same look).
import StatusChip, { STATUS_ORDER, knownStatus } from "./StatusChip.jsx";
import { NOT_CHECKED } from "../report/logic/checkStatus.js";

export const MAX_CHIPS = 3;
export const NOTHING_CHECKED = "Not checked yet";

/** the chips to show: items with a label, worst status first (stable within a status), at most `max` */
export function pickChips(items, max = MAX_CHIPS) {
  const rank = (i) => STATUS_ORDER.indexOf(knownStatus(i.status));
  return (items || [])
    .filter((i) => i && i.label)
    .map((i, at) => ({ i, at }))
    .sort((a, b) => rank(a.i) - rank(b.i) || a.at - b.at)
    .slice(0, max)
    .map(({ i }) => i);
}

/** props: items ([{status, label, id?}]), max (default 3) */
export default function CheckSummary({ items, max = MAX_CHIPS }) {
  const chips = pickChips(items, max);
  return (
    <ul className="check-summary" aria-label="Check summary">
      {chips.length ? (
        chips.map((c) => (
          <li key={c.id ?? c.label}>
            <StatusChip status={c.status} label={c.label} />
          </li>
        ))
      ) : (
        <li>
          <StatusChip status={NOT_CHECKED} label={NOTHING_CHECKED} />
        </li>
      )}
    </ul>
  );
}
