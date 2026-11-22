// The record that was read (#xResult): FMB link, A-Register view or Patta view.
import { PattaResult, AregResult } from "../PattaResult.jsx";

export default function EservicesResult({ result, isFmb, isAreg }) {
  return (
    <div id="xResult">
      {result &&
        (isFmb ? (
          <a className="dbtn link" href={result.r.pdf_url} target="_blank" rel="noreferrer">
            Open FMB sketch (PDF)
          </a>
        ) : isAreg ? (
          <AregResult r={result.r} sid={result.sid} />
        ) : (
          <PattaResult r={result.r} sid={result.sid} />
        ))}
    </div>
  );
}
