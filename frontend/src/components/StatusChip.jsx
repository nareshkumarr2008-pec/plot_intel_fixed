// A check result as a chip: a coloured dot and words, so colour is never the only signal. The website's
// components/checks/StatusChip.tsx looks the same (same class names, same tokens).
import { CLEAR, ADVERSE, CONFIRM, NOT_CHECKED, STATUS_TEXT } from "../report/logic/checkStatus.js";

/** worst first: the order chips are shown in */
export const STATUS_ORDER = [ADVERSE, CONFIRM, CLEAR, NOT_CHECKED];

/** the --st-* token each status is drawn with */
export const STATUS_TOKEN = { [CLEAR]: "clear", [CONFIRM]: "confirm", [ADVERSE]: "adverse", [NOT_CHECKED]: "none" };

export const knownStatus = (s) => (STATUS_ORDER.includes(s) ? s : NOT_CHECKED);

/**
 * props: status (clear | confirm | adverse | not_checked; anything else is shown as not checked),
 *        label (optional text after the dot, e.g. "No open loans"; without it the chip shows the status word)
 */
export default function StatusChip({ status, label }) {
  const s = knownStatus(status);
  const word = STATUS_TEXT[s];
  const sayWord = label && !label.toLowerCase().includes(word.toLowerCase());
  return (
    <span className={`st-chip st-${STATUS_TOKEN[s]}`}>
      <span className="st-dot" aria-hidden="true" />
      {sayWord && <span className="st-sr">{word}: </span>}
      {label || word}
    </span>
  );
}
