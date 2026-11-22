import { Kv } from "../../bodies/ui/Kv.jsx";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { dmy } from "../../logic.js";

// Body of the Patta / Chitta card: provenance, key fields, raw rows, TNGIS guideline text, view link.
export function PattaBody({ p, f }) {
  if (!f.patta) return <NotChecked what="patta / chitta (eservices.tn.gov.in limits how often it can be read)" />;
  const fl = Object.entries(f.patta.fields || {});
  const pm =
    (f.patta.surveys || []).length &&
    !f.patta.surveys.some(
      (x) => String(x).split("/")[0].trim().toUpperCase() === String(p.survey_no).trim().toUpperCase(),
    );
  const prow = (f.patta.rows || []).filter((r) => Array.isArray(r) && r.length > 2).length
    ? f.patta.rows.filter((r) => r.length > 2)
    : null;
  return (
    <>
      {pm ? (
        <div className="alert warn">
          <b>
            This Patta lists survey {f.patta.surveys.join(", ")}, but this plot is survey {p.survey_no}.
          </b>{" "}
          Check the right Patta was used.
        </div>
      ) : null}
      <div className="src">
        {f.patta.source === "upload"
          ? `Source: Patta uploaded by the user (“${f.patta.filename || "file"}”)`
          : f.patta.source === "tslr"
            ? "Source: TSLR extract – Town Survey Land Register (eservices.tn.gov.in)"
            : f.patta.source === "tngis"
              ? "Source: TNGIS Tamil Nilam – GI Viewer (Revenue records)"
              : "Source: Revenue Department (eservices.tn.gov.in)"}{" "}
        · read {dmy(f.patta.when)}
      </div>
      {fl.length ? <Kv rows={fl.map(([k, v]) => [k, String(v ?? "")])} /> : null}
      {prow ? (
        <table className="tb">
          <tbody>
            {prow.map((r, i) => (
              <tr key={i}>
                {r.map((c, k) => (i === 0 && f.patta.source === "upload" ? <th key={k}>{c}</th> : <td key={k}>{c}</td>))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      {f.tngis?.guideline ? (
        <div className="src">
          <b>Guideline value (TNGIS):</b> {f.tngis.guideline.replace(/\s+/g, " ").slice(0, 300)}
        </div>
      ) : null}
      {f.patta.view_url ? (
        <div className="noprint">
          <a className="text-link" href={f.patta.view_url} target="_blank" rel="noreferrer">
            Open the Patta view
          </a>
        </div>
      ) : null}
    </>
  );
}
