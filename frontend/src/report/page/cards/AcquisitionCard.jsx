import { Card } from "../../bodies/ui/Card.jsx";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { ADVERSE, CLEAR } from "../../logic/checkStatus.js";
import { dmy } from "../../logic/dates.js";
import { StatusTag } from "../StatusTag.jsx";

const KIND = {
  notice: "Notice",
  declaration: "Declaration",
  "social impact study": "Social impact study",
  amendment: "Amendment",
  errata: "Errata",
  withdrawal: "Withdrawal",
};

function Notices({ list, survey }) {
  return (
    <table className="tb">
      <tbody>
        <tr>
          <th>Date</th>
          <th>What</th>
          <th>For</th>
          {survey ? <th>Survey listed</th> : null}
          <th>Gazette</th>
        </tr>
        {list.map((n, i) => (
          <tr key={i}>
            <td>{n.date ? dmy(n.date) : "–"}</td>
            <td>
              {KIND[n.kind] || "Notice"}
              {n.act ? <small className="dt">{[n.act, n.sec].filter(Boolean).join(", ")}</small> : null}
            </td>
            <td>{n.purpose || "–"}</td>
            {survey ? <td>{n.match || "–"}</td> : null}
            <td>
              {n.url ? (
                <a className="text-link" href={n.url} target="_blank" rel="noreferrer">
                  No. {n.issue || "?"}
                </a>
              ) : (
                `No. ${n.issue || "?"}`
              )}
              {n.no ? <small className="dt">{n.no}</small> : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Land acquisition notices in the state gazette that list this survey, and the other notices for its village. */
export function AcquisitionCard({ p, c }) {
  const A = p.acquisition,
    D = c?.data || {};
  return (
    <Card ic="doc" title="Land acquisition notices" sub="Tamil Nadu Government Gazette" badge={<StatusTag c={c} />}>
      {A?.status !== "ok" ? (
        <NotChecked what="the gazette acquisition notices are not loaded on this server" />
      ) : (
        <>
          <div className="src">Source: {A.source}</div>
          {D.named?.length ? (
            <>
              <div className={c.status === ADVERSE ? "alert bad" : "alert warn"}>
                <b>{c.finding}.</b> {c.action}
              </div>
              <p className="lbl">Notices that list S.No. {p.survey_no}{p.subdiv ? "/" + p.subdiv : ""}</p>
              <Notices list={D.named} survey />
            </>
          ) : (
            <div className={c.status === CLEAR ? "alert good" : "alert warn"}>
              <b>{c.finding}.</b> {c.status === CLEAR ? "" : c.action}
            </div>
          )}
          {D.village?.length ? (
            <>
              <p className="lbl">
                Other notices for {p.village} village
                {A.village_total > D.village.length ? ` (latest ${D.village.length} of ${A.village_total})` : ""}
              </p>
              <Notices list={D.village} />
            </>
          ) : null}
          {D.unread?.length ? (
            <>
              <p className="lbl">Notices for {p.village} village whose survey list could not be read</p>
              <Notices list={D.unread} />
            </>
          ) : null}
          <div className="m">
            Read from the gazette's schedules: village names are matched by spelling, and a notice can be withdrawn or
            lapse later without the gazette saying so here. The Collector's office has the current position.
          </div>
        </>
      )}
    </Card>
  );
}
