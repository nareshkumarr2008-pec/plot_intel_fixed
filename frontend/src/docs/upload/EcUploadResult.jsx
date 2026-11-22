// What an uploaded EC says, for the plot it was applied to.
import { aiLabel } from "../../lib/names.js";
import { ReportButton } from "../shared.jsx";
import { sameSurvey } from "../uploadLogic.js";

export default function EcUploadResult({ p, r }) {
  const e = r.ec || {};
  const L = r.loans || {},
    open = L.open_loans || 0;
  const surveys = String(e.survey || "")
    .split(/[ ,]+/)
    .filter(Boolean);
  return (
    <>
      {!sameSurvey(surveys, p.survey_no) && (
        <div className="loanbox bad">
          <b>
            This EC is for survey {e.survey}, but the plot is survey {p.survey_no}.
          </b>
          <div className="m">Check you uploaded the right EC. The report will show this warning.</div>
        </div>
      )}
      <table className="dtab">
        <tbody>
          <tr>
            <th>SRO</th>
            <td>{e.sro || "–"}</td>
          </tr>
          <tr>
            <th>Village</th>
            <td>{e.reg_village || "–"}</td>
          </tr>
          <tr>
            <th>Survey</th>
            <td>{e.survey || "–"}</td>
          </tr>
          <tr>
            <th>Period</th>
            <td>
              {e.from || "?"} to {e.to || "?"}
            </td>
          </tr>
        </tbody>
      </table>
      <div className={"loanbox " + (open ? "bad" : "")}>
        <b>{L.verdict || ""}</b>
        <div className="m">
          {(L.entries || []).length} document(s) read · {(L.loans || []).length} loan(s) found · read by{" "}
          {aiLabel(L.method)}
        </div>
      </div>
      <div className="ecbtns">
        <ReportButton />
        <a className="dbtn link" href={r.download_url} target="_blank" rel="noopener noreferrer">
          Open the EC
        </a>
      </div>
    </>
  );
}
