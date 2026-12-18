// One check in a section: its status chip, what it is, what was found, what to do, and (the first time a record's
// word appears) the word explained in plain language.
import StatusChip from "../components/StatusChip.jsx";
import { NOT_CHECKED } from "../report/logic/checkStatus.js";

/** the first sentence of a glossary meaning */
export const firstSentence = (text) => String(text || "").split(/(?<=\.)\s/)[0];

export default function FindingRow({ check, term }) {
  const done = check.status !== NOT_CHECKED;
  return (
    <li className={`finding${done ? "" : " finding-todo"}`} data-check={check.id}>
      <div className="finding-head">
        <StatusChip status={check.status} />
        <h3>{check.label}</h3>
      </div>
      {check.finding && <p className="finding-text">{check.finding}</p>}
      {done && check.action && <p className="finding-action">{check.action}</p>}
      {term && (
        <p className="finding-term">
          <dfn>{term.term}</dfn>: {firstSentence(term.meaning)}
        </p>
      )}
    </li>
  );
}
