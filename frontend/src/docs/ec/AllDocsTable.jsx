// "All N documents in this EC" (collapsed list under the loan verdict).
export default function AllDocsTable({ all }) {
  return (
    <details className="ecgrp">
      <summary className="ecgrp-h">All {all.length} documents in this EC</summary>
      <table className="dtab ltab">
        <tbody>
          <tr>
            <th>Doc no / Date</th>
            <th>Type</th>
            <th>Parties (English)</th>
            <th className="num">Amount</th>
          </tr>
          {all.map((e, i) => (
            <tr key={i}>
              <td className="nw">
                <div className="ecdoc">{e.docNo}</div>
                <div className="ecsub">{e.date}</div>
              </td>
              <td>
                <div>{e.nature}</div>
                <div className="ecsub">{e.kind}</div>
              </td>
              <td>
                {e.executant && (
                  <div className="ecsub">
                    <b>From:</b> {e.executant}
                    {e.executantTa && <div className="ecsub">{e.executantTa}</div>}
                  </div>
                )}
                {e.claimant && (
                  <div className="ecsub">
                    <b>To:</b> {e.claimant}
                    {e.claimantTa && <div className="ecsub">{e.claimantTa}</div>}
                  </div>
                )}
                {!e.executant && !e.claimant && <span className="ecsub">—</span>}
              </td>
              <td className="nw num">{e.amount || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
