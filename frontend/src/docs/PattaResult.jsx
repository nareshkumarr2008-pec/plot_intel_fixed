// Result blocks of the Patta / A-Register / TSLR dialogs (were renderPatta / renderAreg in docs.js).
// Also used by the upload dialog.
import { enc } from "../lib/api.js";
import { AREG_TXT } from "./tiles.js";
import { ReportButton } from "./shared.jsx";
import { restrictedLabels, wordsText } from "./eservices.logic.js";

const s = (v) => String(v ?? "");

/** Patta / Chitta record: fields table, rows table, portal table, PDF link. r = fetcher result, sid = session id */
export function PattaResult({ r, sid }) {
  const f = r.fields || {},
    rows = r.rows || [];
  let rowsTable = null;
  if (rows.length && Array.isArray(rows[0])) {
    // fetcher returns rows as lists of cells
    const multi = rows.filter((x) => x.length > 2); // 2-cell rows are already in the fields table
    if (multi.length)
      rowsTable = (
        <table className="dtab">
          <tbody>
            {multi.map((x, i) => (
              <tr key={i}>
                {x.map((c, j) => (
                  <td key={j}>{s(c)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      );
  } else if (rows.length) {
    const cols = Object.keys(rows[0]);
    rowsTable = (
      <table className="dtab">
        <tbody>
          <tr>
            {cols.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
          {rows.map((rw, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c}>{s(rw[c])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  return (
    <>
      {Object.keys(f).length > 0 && (
        <table className="dtab">
          <tbody>
            {Object.entries(f).map(([k, v]) => (
              <tr key={k}>
                <th>{k}</th>
                <td>{s(v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {rowsTable}
      {r.table_html && (
        <details>
          <summary>Portal table as shown</summary>
          <iframe
            className="dframe"
            sandbox=""
            srcDoc={`<meta charset=utf-8><style>body{font:12px system-ui}td,th{border:1px solid #ccc;padding:3px}</style><table>${r.table_html}</table>`}
          />
        </details>
      )}
      {r.pdf_available && (
        <a className="dbtn link" href={`/api/docs/patta/download/${enc(sid)}`} target="_blank" rel="noreferrer">
          Download Patta PDF
        </a>
      )}
      <div className="dhint">
        Owner details shown for this request only. Confirm against the official extract before acting.
      </div>
    </>
  );
}

/**
 * A-Register result: land-type verdict box, words found, the record, PDF link, "Prepare land report".
 * `tslr` (TSLR dialog): the PDF link is the TSLR extract (/api/docs/tslr/download) instead of the A-Register one.
 */
export function AregResult({ r, sid, tslr = false }) {
  const L = r.land || {};
  const labels = L.labels || [];
  const words = wordsText(L);
  const head =
    L.verdict === "restricted" ? (
      <div className="loanbox bad">
        <b>Flag: {restrictedLabels(L).join(", ")}</b>
        <div className="m">
          This kind of land usually cannot be sold privately. Open the extract below and confirm before going further.
        </div>
      </div>
    ) : L.verdict === "private" ? (
      <div className="loanbox good">
        <b>Private (ryotwari) land</b>
        <div className="m">
          No temple, water-body or poramboke words found in the extract.
          {labels.length ? " Also noted: " + labels.join(", ") + "." : ""}
        </div>
      </div>
    ) : (
      <div className="loanbox">
        <b>{AREG_TXT[L.verdict] || "Land type unclear"}</b>
        <div className="m">
          {labels.length ? labels.join(", ") + ". " : ""}Read the extract below to confirm the land classification.
        </div>
      </div>
    );
  return (
    <>
      {head}
      {words && <div className="dhint">Words found: {words}</div>}
      <PattaResult r={{ ...r, pdf_available: false }} sid={sid} />
      {r.pdf_available && (
        <a
          className="dbtn link"
          href={`/api/docs/${tslr ? "tslr" : "areg"}/download/${enc(sid)}`}
          target="_blank"
          rel="noreferrer"
        >
          {tslr ? "Open TSLR extract (PDF)" : "Open A-Register extract (PDF)"}
        </a>
      )}
      <div className="ecbtns">
        <ReportButton />
      </div>
    </>
  );
}
