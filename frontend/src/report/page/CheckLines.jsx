import { StatusTag } from "./StatusTag.jsx";

/** Smaller checks read from a card's record, one line each under the card body: label, badge, finding, rule. */
export function CheckLines({ checks }) {
  const list = checks.filter(Boolean);
  if (!list.length) return null;
  return (
    <div className="chklines">
      {list.map((c) => (
        <div className="chkline" key={c.id}>
          <div>
            <span className="lbl">{c.label}</span> <StatusTag c={c} />
          </div>
          <div>{c.finding}.</div>
          {c.severity && c.rule ? <div className="m">{c.rule}</div> : null}
        </div>
      ))}
    </div>
  );
}
