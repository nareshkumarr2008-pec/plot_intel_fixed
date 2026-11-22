import { aiLabel } from "../../../lib/names.js";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { dmy, years } from "../../logic.js";
import { T } from "../T.jsx";

// Body of the encumbrance-certificate card: provenance, counts, loans and transactions tables.
export function EcBody({ p, ec, L }) {
  if (!ec) return <NotChecked what="the encumbrance certificate was not fetched for this plot" />;
  const yrs = years(ec.from, ec.to),
    docs = L?.entries || [],
    loans = L?.loans || [];
  const mismatch = !String(ec.survey)
    .split(/[ ,]+/)
    .filter(Boolean)
    .some((x) => x.split("/")[0].trim().toUpperCase() === String(p.survey_no).trim().toUpperCase());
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
      </div>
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
                <th>Doc no</th>
                <th>Date</th>
                <th>Type</th>
                <th>Lender</th>
                <th>Amount</th>
                <th>Status</th>
              </tr>
              {loans.map((l, i) => (
                <tr key={i}>
                  <td>{l.doc_no}</td>
                  <td>{l.date}</td>
                  <td>{l.nature}</td>
                  <td>{l.claimant || "–"}</td>
                  <td>{l.amount ? "₹" + l.amount : "–"}</td>
                  <td>{l.status === "open" ? T("Open", "bad") : T("Released · " + l.closed_by.join(", "), "ok")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {docs.length ? (
        <>
          <h4>Transaction details</h4>
          <table className="tb">
            <tbody>
              <tr>
                <th>Doc no</th>
                <th>Date</th>
                <th>Type</th>
                <th>From</th>
                <th>To</th>
                <th>Consideration</th>
              </tr>
              {docs.map((d, i) => (
                <tr key={i}>
                  <td>{d.doc_no}</td>
                  <td>{d.date}</td>
                  <td>{d.nature}</td>
                  <td>{d.executant || "–"}</td>
                  <td>{d.claimant || "–"}</td>
                  <td>{d.amount ? "₹" + d.amount : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {L?.unmatched_closers?.length ? (
        <div className="nc">
          Receipts/releases that name no loan in this EC (may close a loan registered before the EC period):{" "}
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
        EC read by {aiLabel(L?.method)}. A loan counts as released only when a receipt/release in this EC names its
        document number.
      </div>
    </>
  );
}
