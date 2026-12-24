// The loan verdict, summary stats, latest owner, and grouped loan tables of an EC.
import { ReportButton } from "../shared.jsx";
import LoanTable from "./LoanTable.jsx";
import AllDocsTable from "./AllDocsTable.jsx";

export default function LoanBox({ loans }) {
  if (loans.status === "loading")
    return (
      <div className="dstatus">
        <span className="spin" aria-hidden="true" />
        Checking this EC for loans…
      </div>
    );
  if (loans.status === "error")
    return (
      <>
        <div className="dstatus err">Loan check failed: {loans.message}</div>
        <div className="ecbtns">
          <ReportButton />
        </div>
      </>
    );
  const v = loans.view;
  const openLoans = v.openLoans ?? v.loans.filter((x) => x.cls === "open");
  const closedLoans = v.closedLoans ?? v.loans.filter((x) => x.cls !== "open");
  return (
    <>
      <div className={`loanbox ${v.cls}`}>
        <b>{v.verdict}</b>
        <div className="ecstats">
          <span className={`ecstat ${openLoans.length ? "bad" : "good"}`}>
            <strong>{openLoans.length}</strong> Open
          </span>
          <span className="ecstat">
            <strong>{closedLoans.length}</strong> Closed
          </span>
          <span className="ecstat">
            <strong>{v.totalDocs ?? v.all.length}</strong> Documents
          </span>
        </div>
        {v.latestOwner?.nameEn && (
          <div className="ecowner">
            <span className="lbl">Latest owner (from {v.latestOwner.nature} {v.latestOwner.docNo}, {v.latestOwner.date})</span>
            <strong className="en">{v.latestOwner.nameEn}</strong>
            {v.latestOwner.nameTa && <span className="ta">{v.latestOwner.nameTa}</span>}
          </div>
        )}
        <div className="m">
          Read by {v.method}
          {v.note ? " · " + v.note : ""}. A loan counts as closed only when a receipt or release in this EC names its
          document number. Loans registered before the EC period, or never registered, do not appear.
        </div>
      </div>

      {openLoans.length > 0 && (
        <div className="ecgrp">
          <div className="ecgrp-h bad">Open loans ({openLoans.length})</div>
          <LoanTable loans={openLoans} />
        </div>
      )}

      {closedLoans.length > 0 && (
        <details className="ecgrp" open={openLoans.length === 0}>
          <summary className="ecgrp-h">Closed / released loans ({closedLoans.length})</summary>
          <LoanTable loans={closedLoans} />
        </details>
      )}

      {v.unmatched && (
        <div className="dhint">
          Receipts or releases that name no loan in this EC (they may close an older loan): {v.unmatched}
        </div>
      )}
      <div className="ecbtns">
        <ReportButton />
      </div>
      {v.all.length > 0 && <AllDocsTable all={v.all} />}
    </>
  );
}
