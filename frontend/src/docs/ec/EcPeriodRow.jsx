// From / To dates, period presets, survey number, sub-division and parent-survey toggle.
import { yearsBackStart } from "../ecLogic.js";

const PRESETS = [5, 13, 30];

export default function EcPeriodRow({
  from,
  setFrom,
  to,
  setTo,
  sv,
  setSv,
  sd,
  setSd,
  sdRef,
  includeParents,
  setIncludeParents,
}) {
  return (
    <>
      <div className="dgrid4">
        <label>
          From
          <input type="date" id="eF" value={from} onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label>
          To
          <input type="date" id="eT" value={to} onChange={(e) => setTo(e.target.value)} />
        </label>
        <label>
          Survey number
          <input id="eSv" value={sv} onChange={(e) => setSv(e.target.value)} />
        </label>
        <label>
          Sub-division
          <input id="eSd" ref={sdRef} value={sd} placeholder="If any" onChange={(e) => setSd(e.target.value)} />
        </label>
      </div>
      <div className="dhint ecpick">
        <span>Period:</span>
        {PRESETS.map((y) => {
          const val = yearsBackStart(y);
          return (
            <button
              key={y}
              type="button"
              className={`linkbtn${from === val ? " on" : ""}`}
              onClick={() => setFrom(val)}
            >
              Last {y} years
            </button>
          );
        })}
        {sd.trim() && setIncludeParents ? (
          <label className="inl">
            <input
              type="checkbox"
              id="eParentsChk"
              checked={includeParents}
              onChange={(e) => setIncludeParents(e.target.checked)}
            />
            Include parent surveys
          </label>
        ) : null}
      </div>
    </>
  );
}
