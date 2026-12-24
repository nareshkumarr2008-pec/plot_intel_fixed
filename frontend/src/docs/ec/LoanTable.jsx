// The loans found in an EC, one row each with English names and Tamil subtitle when present.
export default function LoanTable({ loans }) {
  return (
    <table className="dtab ltab">
      <tbody>
        <tr>
          <th>Doc no / Date</th>
          <th>Type</th>
          <th>Lender &amp; Borrower</th>
          <th className="num">Amount</th>
          <th>Status</th>
        </tr>
        {loans.map((e, i) => (
          <tr key={i}>
            <td className="nw">
              <div className="ecdoc">{e.docNo}</div>
              <div className="ecsub">{e.date}</div>
            </td>
            <td>{e.nature}</td>
            <td>
              <div className="ecparty">{e.claimant || "—"}</div>
              {e.claimantTa && <div className="ecsub">{e.claimantTa}</div>}
              {e.executant && <div className="ecsub">From: {e.executant}</div>}
            </td>
            <td className="nw num">{e.amount || "—"}</td>
            <td className={e.cls}>
              <span className={`ecpill ${e.cls}`}>{e.cls === "open" ? "OPEN" : "Closed"}</span>
              {e.cls !== "open" && e.status !== "closed" && <div className="ecsub">{e.status}</div>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
