import { ownership } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { s } from "./ui/s.js";

// ownership: Patta owner + EC transfers
export function OwnershipBody({ f }) {
  const o = ownership(f);
  if (!f.patta && !f.ec)
    return <NotChecked what="ownership – fetch or upload the Patta (current owner) or the EC (owner history)" />;
  return (
    <>
      <Kv
        rows={[
          [
            "Owner as per Patta",
            o.pattaOwner ? s(o.pattaOwner) : f.patta ? "Not read from the Patta" : "Patta not checked",
          ],
          [
            "Latest transfer in EC",
            o.last ? (
              <>
                {`${s(o.last.nature)} ${s(o.last.doc_no)} (${s(o.last.date || "")}): ${s(o.last.executant || "?")} → `}
                <b>{s(o.last.claimant || "?")}</b>
              </>
            ) : f.ec ? (
              o.transfers.length ? (
                `${o.transfers.length} transfer(s) found, but names were not read`
              ) : (
                "No sale, gift or settlement in this EC"
              )
            ) : (
              "EC not checked"
            ),
          ],
          [
            "Patta and EC agree",
            o.match === null ? (
              "–"
            ) : o.match ? (
              "Yes – the Patta owner is the buyer in the latest transfer"
            ) : (
              <b>No – the Patta owner is not the buyer in the latest EC transfer</b>
            ),
          ],
        ]}
      />
      {o.match === false ? (
        <div className="alert bad">
          <b>Owner mismatch.</b> The Patta is in a different name from the latest buyer in the EC. The Patta may not be
          updated (mutation pending), or a sale is not registered. Confirm before paying.
        </div>
      ) : null}
      {o.named.length ? (
        <>
          <h4>Ownership chain from the EC</h4>
          <table className="tb">
            <tbody>
              <tr>
                <th>Doc no</th>
                <th>Date</th>
                <th>Type</th>
                <th>From</th>
                <th>To</th>
              </tr>
              {o.named.map((e, i) => (
                <tr key={i}>
                  <td>{s(e.doc_no)}</td>
                  <td>{s(e.date)}</td>
                  <td>{s(e.nature)}</td>
                  <td>{s(e.executant || "–")}</td>
                  <td>{s(e.claimant || "–")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : f.ec && o.transfers.length ? (
        <div className="nc">
          <b>Names not read</b> The EC's {o.transfers.length} transfer(s) are listed under the EC section without names. Set
          EC_USE_AI=true in fetcher/.env to read names (they go to the AI provider), or check the EC PDF.
        </div>
      ) : null}
      <div className="m">Owner names are shown on this report only. They are not sent to the AI that writes the summary.</div>
    </>
  );
}
