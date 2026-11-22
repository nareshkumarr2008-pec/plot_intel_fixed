// TNREGINET shows at most 200 entries: the options to get the EC anyway.
import { lastYearsFrom } from "../ecLogic.js";

export default function TooBigResult({ result, setFrom, st, goUpload }) {
  return (
    <>
      <div className="loanbox">
        <b>This EC is too big to show on screen</b>
        <div className="m">
          TNREGINET says: “{result.message}”. It means survey {result.survey} has more than 200 registered entries in
          this period, so the site only emails the PDF.
        </div>
      </div>
      <div className="rprun">
        <b>Ways to get it</b>
        <ol style={{ margin: "6px 0 0 18px" }}>
          {result.subMissing && (
            <li>
              <b>Add the sub-division</b> (from the Patta or FMB) and search again. This usually brings it under 200.
            </li>
          )}
          <li>
            <b>Search a shorter period</b>, e.g. the last 13 years.{" "}
            <a
              href="#"
              id="eShort"
              onClick={(ev) => {
                ev.preventDefault();
                setFrom(lastYearsFrom(13));
                st.ok("Period set to the last 13 years. Press Get captcha.");
              }}
            >
              Set the last 13 years
            </a>
          </li>
          <li>
            <b>Get the full EC by email</b>: search the same survey on tnreginet.gov.in yourself, enter your email
            when asked, then upload the PDF here with{" "}
            <a href="#" id="eUp" onClick={goUpload}>
              Upload EC / Patta
            </a>
            . The loan check runs on it the same way.
          </li>
        </ol>
      </div>
    </>
  );
}
