import { fmtIN as fmt } from "../../lib/format.js";
import { Icon } from "../bodies/ui/Icon.jsx";
import { StatusTag } from "./StatusTag.jsx";
import { areaUnits } from "../logic/plot.js";

/** The multi-survey report's opening table: each survey's owner, land type, area and result, and the block checks. */
export function BlockSummary({ model }) {
  const { members, own, area } = model;
  return (
    <section className="rsec" id="blockSummary">
      <div className="sh">
        <div className="si">
          <Icon n="plot" />
        </div>
        <div className="st">
          <div className="eyebrow">{members.length} surveys in this report</div>
          <h2>
            The surveys at a <em>glance</em>
          </h2>
        </div>
      </div>
      <div className="sc">
        <div className="tbw">
          <table className="tb blk">
            <tbody>
              <tr>
                <th>Survey</th>
                <th>Owner on the patta</th>
                <th>Land type</th>
                <th>Area on the map</th>
                <th>Risk</th>
                <th>Result</th>
              </tr>
              {members.map((m, i) => (
                <tr key={m.p.id ?? i}>
                  <td>
                    <a href={`#sv-${i}`}>S.No. {m.label}</a>
                  </td>
                  <td>{m.f.patta?.fields?.["Owner(s)"] || <span className="m">Patta not read</span>}</td>
                  <td>{m.f.patta?.fields?.["Land type"] || "–"}</td>
                  <td>{fmt(areaUnits(m.p).sqft)} sq ft</td>
                  <td>
                    {m.model.sc.total} · {m.model.sc.level}
                  </td>
                  <td>{m.model.sc.verdict.label}</td>
                </tr>
              ))}
              <tr className="tot">
                <td>All {members.length}</td>
                <td />
                <td />
                <td>
                  {fmt(area.sqft)} sq ft
                  <small> · {area.acres.toFixed(2)} acre</small>
                </td>
                <td colSpan={2}>Each score part takes the survey with the most points.</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div className="blkchk">
          {own.map((c) => (
            <div className="blkc" key={c.id}>
              <div className="ft">
                <b>{c.label}</b> <StatusTag c={c} />
              </div>
              <div>{c.finding}.</div>
              {c.severity && c.action ? (
                <p>
                  <span className="lbl">What to do</span> {c.action}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
