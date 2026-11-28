// What an uploaded Patta says, for the plot it was applied to.
import { TONE } from "../../lib/status.js";
import { aiLabel } from "../../lib/names.js";
import { ReportButton } from "../shared.jsx";
import { sameSurvey } from "../uploadLogic.js";

export default function PattaUploadResult({ p, r, hasEC, onFetchEC }) {
  const P = r.patta || {};
  const fl = Object.entries(P.fields || {});
  const rows = P.rows || [];
  return (
    <>
      {!sameSurvey(P.surveys, p.survey_no) && (
        <div className={`loanbox ${TONE.adverse}`}>
          <b>
            This Patta lists survey {(P.surveys || []).join(", ")}, not survey {p.survey_no}.
          </b>
          <div className="m">Check that this is the right Patta. The report shows this warning.</div>
        </div>
      )}
      {fl.length > 0 && (
        <table className="dtab">
          <tbody>
            {fl.map(([k, v]) => (
              <tr key={k}>
                <th>{k}</th>
                <td>{String(v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {rows.length > 1 && (
        <table className="dtab">
          <tbody>
            <tr>
              {rows[0].map((h, i) => (
                <th key={i}>{h}</th>
              ))}
            </tr>
            {rows.slice(1).map((rw, i) => (
              <tr key={i}>
                {rw.map((c, j) => (
                  <td key={j}>{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="dhint">Read by {aiLabel(r.method)}. Owner details are shown for this request only.</div>
      {!hasEC && (
        <div className="rprun">
          <b>Next: loans and owner history from the EC</b> The Patta gives the current owner. The EC shows every sale
          and loan on survey {p.survey_no}. Fetch it from tnreginet.gov.in (one captcha) and the report opens on its
          own.
        </div>
      )}
      <div className="ecbtns">
        {!hasEC && (
          <button type="button" className="dbtn" id="uFetchEC" onClick={onFetchEC}>
            Fetch EC and loans for this survey
          </button>
        )}
        <ReportButton />
      </div>
    </>
  );
}
