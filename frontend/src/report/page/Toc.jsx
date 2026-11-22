import { T } from "./T.jsx";

/** "To confirm" items (legacy tocHtml). */
export function Toc({ items }) {
  if (!items.length) return <div className="m">Nothing specific to confirm from the records checked.</div>;
  return items.map((i, n) => (
    <div className="toc" key={n}>
      <div className="tt">
        <b>{i.title}</b>
        {T("Record", "tint")}
      </div>
      <p>{i.detail}</p>
      {i.source ? <div className="src">Source: {i.source}</div> : null}
    </div>
  ));
}
