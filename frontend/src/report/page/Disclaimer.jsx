// Closing disclaimer + the "who wrote this summary" line.
export function Disclaimer({ by }) {
  return (
    <div className="disc">
      <div className="wm">
        Plot<span className="slash">Choice</span>
      </div>
      <p>
        <b>Important.</b> This is an automated PlotChoice report built from government websites (TNGIS,
        tnreginet.gov.in, eservices.tn.gov.in) and public highway and TASMAC shop data at the time shown above. It
        is not a legal opinion. Checks marked “Not checked” were not done. Confirm every finding with the original
        records and a property advocate before paying.
      </p>
      <div className="m" id="rBy">
        {by}
      </div>
    </div>
  );
}
