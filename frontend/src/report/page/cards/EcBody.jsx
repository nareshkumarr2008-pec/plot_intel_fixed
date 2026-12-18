import { aiLabel } from "../../../lib/names.js";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { Tag } from "../../bodies/ui/Tag.jsx";
import { dmy, years, ecSurveyMismatch } from "../../logic.js";
import { EcYears } from "./EcYears.jsx";

/** the documents that close a loan, each with its date from the EC entries: [{ doc, date }] */
export function releases(l, L) {
  const by = new Map((L?.entries || []).map((e) => [e.doc_no, e.date]));
  return (l.closed_by || []).map((c) => {
    const doc = String(c).replace(/\s*\(matched by date\)$/, "");
    return { doc: doc + (doc !== c ? " (matched by date)" : ""), date: by.get(doc) || "" };
  });
}

export function EcBody({ p, ec, L }) {
  if (!ec) return <NotChecked what="the encumbrance certificate was not fetched for this plot" />;
  const yrs = years(ec.from, ec.to),
    docs = L?.entries || [],
    loans = L?.loans || [];
  const mismatch = ecSurveyMismatch(ec, p);
  return (
    <>
      {mismatch ? (
        <div className="alert warn">
          <b>
            This EC was searched for survey {ec.survey}, but this plot is survey {p.survey_no}.
          </b>{" "}
          Fetch the EC again for this survey before relying on it.
        </div>
      ) : null}
      <div className="src">
        {ec.source === "upload"
          ? `Source: EC uploaded by the user (“${ec.filename || "file"}”), issued by the Tamil Nadu Registration Department`
          : "Source: Tamil Nadu Registration Department (tnreginet.gov.in)"}
        {ec.sro ? ` · ${ec.sro} SRO` : ""}
        {ec.reg_district ? ", " + ec.reg_district : ""}
        {ec.reg_village ? ` · village “${ec.reg_village}”` : ""}
        {L?.offices?.length > 1 ? ` · read together with the EC from ${L.offices.filter((o) => o !== ec.sro).join(" and ")}` : ""}
      </div>
      {ec.parent_surveys?.length ? (
        <div className="src" id="ecParents">
          Searched with parent surveys {ec.parent_surveys.join(", ")}
        </div>
      ) : null}
      <div className="stats">
        <div>
          <b>{yrs}</b>
          <span>Years covered</span>
        </div>
        <div>
          <b>{docs.length}</b>
          <span>Documents</span>
        </div>
        <div>
          <b>{loans.length}</b>
          <span>Loans found</span>
        </div>
        <div className={L?.open_loans ? "sbad" : "sgood"}>
          <b>{L?.open_loans ?? "–"}</b>
          <span>Open loans</span>
        </div>
      </div>
      <p className="lead">
        {ec.nil
          ? `TNREGINET returned: “${ec.message || "No Documents registered during the Search Period."}” for survey ${ec.survey} from ${dmy(ec.from)} to ${dmy(ec.to)}.`
          : `EC searched for survey ${ec.survey}${ec.subdiv ? "/" + ec.subdiv : ""} from ${dmy(ec.from)} to ${dmy(ec.to)}. ${L?.verdict || ""}`}
      </p>
      {loans.length ? (
        <>
          <h4>Mortgage details</h4>
          <table className="tb">
            <tbody>
              <tr>
                <th>Lender</th>
                <th>Amount</th>
                <th>Type</th>
                <th>Created</th>
                <th>Released</th>
              </tr>
              {loans.map((l, i) => (
                <tr key={i}>
                  <td>{l.claimant || "–"}</td>
                  <td>{l.amount ? "₹" + l.amount : "–"}</td>
                  <td>{l.nature}</td>
                  <td>
                    Doc {l.doc_no}
                    {l.date ? <small className="dt">{l.date}</small> : null}
                  </td>
                  <td>
                    {l.status === "open" ? (
                      <Tag cls="bad">Open: no release found</Tag>
                    ) : releases(l, L).length ? (
                      releases(l, L).map((r, j) => (
                        <div key={j}>
                          <Tag cls="ok">Released · Doc {r.doc}</Tag>
                          {r.date ? <small className="dt">{r.date}</small> : null}
                        </div>
                      ))
                    ) : (
                      <Tag cls="ok">Released</Tag>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      <EcYears ec={ec} entries={docs} />
      {docs.length ? (
        <>
          <h4>Transaction details</h4>
          <table className="tb">
            <tbody>
              <tr>
                <th>Doc no</th>
                {docs.some((d) => d.office) ? <th>Office</th> : null}
                <th>Date</th>
                <th>Type</th>
                <th>From</th>
                <th>To</th>
                <th>Consideration</th>
                {docs.some((d) => d.extent) ? <th>Extent</th> : null}
              </tr>
              {docs.map((d, i) => (
                <tr key={i}>
                  <td>{d.doc_no}</td>
                  {docs.some((x) => x.office) ? <td>{d.office || "–"}</td> : null}
                  <td>{d.date}</td>
                  <td>{d.nature}</td>
                  <td>{d.executant || "–"}</td>
                  <td>{d.claimant || "–"}</td>
                  <td>{d.amount ? "₹" + d.amount : "–"}</td>
                  {docs.some((x) => x.extent) ? <td>{d.extent || "–"}</td> : null}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {L?.unmatched_closers?.length ? (
        <div className="nc">
          Receipts or releases that name no loan in this EC (they may close a loan registered before the EC period):{" "}
          {L.unmatched_closers.join(", ")}
        </div>
      ) : null}
      {ec.download_url ? (
        <div className="noprint">
          <a className="text-link" href={ec.download_url} target="_blank" rel="noreferrer">
            Open the EC PDF
          </a>
        </div>
      ) : null}
      <div className="m">
        {L?.method ? `EC read by ${aiLabel(L.method)}. ` : ""}A loan counts as released only when a receipt or release in
        this EC names its document number.
      </div>
    </>
  );
}
