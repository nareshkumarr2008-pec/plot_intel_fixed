import { STATUS_CLASS } from "../logic/checkStatus.js";

/** Under a site card of a multi-survey report: the result of each survey (the card shows the worst one). */
export function BySurvey({ c }) {
  if (!c?.bySurvey || c.bySurvey.length < 2) return null;
  return (
    <div className="bysv">
      <span className="lbl">By survey</span>
      {c.bySurvey.map((x) => (
        <span key={x.label} className="bysv-i">
          S.No. {x.label} <span className={`tag ${STATUS_CLASS[x.c.status]}`}>{x.c.badge}</span>
        </span>
      ))}
    </div>
  );
}
