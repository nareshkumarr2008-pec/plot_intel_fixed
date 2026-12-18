import { ecYears } from "../../logic/ecYears.js";

const docs = (n) => `${n} document${n === 1 ? "" : "s"}`;

/** Documents registered per year over the EC period: one bar a year, the transactions table below is its table view. */
export function EcYears({ ec, entries }) {
  const Y = ecYears(ec, entries);
  if (!Y) return null;
  const first = Y.bars[0].year,
    last = Y.bars[Y.bars.length - 1].year;
  return (
    <div className="yrs" id="ecYears">
      <h4>Documents registered per year</h4>
      <div className="yrs-box" style={{ "--n": Y.bars.length }}>
        <div
          className="yrs-plot"
          role="img"
          aria-label={`${docs(Y.bars.reduce((a, b) => a + b.n, 0))} from ${first} to ${last}; the most in ${Y.peak.year} (${Y.peak.n}).`}
        >
          <span className="yrs-max">{Y.max}</span>
          <div className="yrs-bars">
            {Y.bars.map((b) => (
              <span key={b.year} className="yr" style={{ "--h": b.n / Y.max }} data-tip={`${b.year}: ${docs(b.n)}`} />
            ))}
          </div>
        </div>
        <div className="yrs-axis">
          <span>{first}</span>
          <span>{last}</span>
        </div>
      </div>
      <div className="m">
        Most in {Y.peak.year}: {docs(Y.peak.n)}. A year with no bar had nothing registered for this survey.
        {Y.undated ? ` ${docs(Y.undated)} with no readable date ${Y.undated === 1 ? "is" : "are"} left out.` : ""}
      </div>
    </div>
  );
}
