// "Land report: what to fetch". The ticked online checks run one dialog after another (docs/chain.js), then the
// report opens. The choice is remembered in this browser (RUN_KEY). For several surveys, each ticked step runs for
// every survey that does not have its record yet.
import { useEffect, useState } from "react";
import { fmtDay, fmtWhen } from "../lib/format.js";
import { useStore } from "../store/useStore.js";
import { openReport } from "../report/openReport.js";
import { surveyLabel } from "../report/logic/plot.js";
import { Modal, DocStatus, useDocStatus } from "./Modal.jsx";
import { ParcelLine } from "./shared.jsx";
import { STEP_INFO, RUN_KEY, offeredSteps, stepDone, groupSteps, startChain } from "./chain.js";

const readSaved = () => {
  try {
    return JSON.parse(localStorage.getItem(RUN_KEY) || "{}");
  } catch {
    return {}; // storage is off
  }
};

const NO_FACTS = {};

export default function RunReportDialog() {
  const p = useStore((s) => s.parcel);
  const group = useStore((s) => s.group);
  const facts = useStore((s) => s.facts);
  const st = useDocStatus();
  const [saved] = useState(readSaved);
  const [picks, setPicks] = useState({}); // what the person ticked / unticked in this dialog

  useEffect(() => {
    if (!p) {
      alert("Click a plot on the map first.");
      useStore.getState().closeDialog();
    }
  }, [p]);
  if (!p) return null;

  const many = group.length > 1;
  const plots = many ? group : [p];
  const factsOf = (q) => facts[q.id] ?? NO_FACTS;
  const offered = [...new Set(plots.flatMap(offeredSteps))];
  /** how many of the plots that offer step k already have its record, and how many offer it */
  const tally = (k) => {
    const mine = plots.filter((q) => offeredSteps(q).includes(k));
    return { have: mine.filter((q) => stepDone(k, factsOf(q), q)).length, of: mine.length };
  };
  const done = Object.fromEntries(offered.map((k) => [k, tally(k).have === tally(k).of]));
  const savedAt = plots.map((q) => factsOf(q)._saved).filter(Boolean);
  const on = (k) => (k in picks ? picks[k] : k in saved ? saved[k] : STEP_INFO[k][3]);

  const runNow = () => {
    useStore.getState().closeDialog({ byUser: true });
    openReport({ force: true });
  };
  const forget = () => {
    plots.forEach((q) => useStore.getState().forgetFacts(q));
    setPicks({}); // the ticks go back to the saved choice
  };
  const go = () => {
    const pick = {};
    offered.forEach((k) => {
      if (!done[k]) pick[k] = on(k); // disabled (already fetched) boxes are not stored
    });
    try {
      localStorage.setItem(RUN_KEY, JSON.stringify({ ...saved, ...pick }));
    } catch {
      /* storage is off */
    }
    startChain(many ? groupSteps(group, pick, factsOf) : offered.filter((k) => !done[k] && pick[k]));
  };
  const fetchedNote = (k) => {
    if (many) {
      const t = tally(k);
      return t.have ? (t.have === t.of ? `Fetched for all ${t.of} surveys` : `Fetched for ${t.have} of ${t.of} surveys`) : "";
    }
    return done[k] ? (factsOf(p)._saved ? "Saved " + fmtDay(factsOf(p)._saved) : "Already fetched") : "";
  };

  return (
    <Modal title="Land report: what to fetch" busy={st.isBusy}>
      {many ? (
        <div className="dparcel" id="runSurveys">
          {group.length} surveys in one report: <b>{group.map((q) => "S.No. " + surveyLabel(q)).join(", ")}</b>
          {" · "}
          {[...new Set(group.map((q) => q.village))].join(", ")}
        </div>
      ) : (
        <ParcelLine p={p} />
      )}
      <div className="dhint">
        Always included, from the map: the survey details and the map checks (road widening, water bodies,
        groundwater, power lines, burial grounds, flood hazard, TASMAC shops and others).
      </div>
      <div className="rprun">
        <b>Online checks</b> Untick any you do not need now. Each one asks you for a captcha or an OTP.
        <div style={{ marginTop: 8 }}>
          {offered.map((k) => {
            const [name, site, step] = STEP_INFO[k];
            return (
              <label key={k} className="inl" style={{ display: "flex", gap: 8, alignItems: "center", margin: "6px 0" }}>
                <input
                  type="checkbox"
                  className="runpick"
                  data-k={k}
                  checked={done[k] ? true : on(k)}
                  disabled={!!done[k]}
                  onChange={(e) => setPicks((s) => ({ ...s, [k]: e.target.checked }))}
                />
                <span>
                  <b>{name}</b> · {site} · {step}
                  {fetchedNote(k) && (
                    <>
                      {" "}
                      <span className="dok">{fetchedNote(k)}</span>
                    </>
                  )}
                </span>
              </label>
            );
          })}
        </div>
        {many ? (
          <div className="dhint">
            Each ticked check runs once for every survey that does not have it yet, so it asks for a captcha or an OTP
            per survey. The EC is one search per village (one captcha for all its surveys), and the TNGIS GI Viewer
            needs its login captcha only once.
          </div>
        ) : null}
        {savedAt.length ? (
          <div className="dhint">
            {many
              ? `Records of ${savedAt.length} of the ${plots.length} surveys were saved earlier and are reused, so no new OTP is needed for them. `
              : `Records for this survey were saved on ${fmtWhen(savedAt[0])} and are reused, so no new OTP is needed. `}
            <button type="button" className="linkbtn" id="runForget" onClick={forget}>
              Forget them and fetch again
            </button>
          </div>
        ) : null}
        <div className="dhint">
          eservices (Patta, A-Register, TSLR) allows only a few OTPs per mobile number a day. You can also upload a
          Patta you already have with Upload EC / Patta.
        </div>
      </div>
      <div className="ecbtns">
        <button type="button" className="dbtn" id="runGo" onClick={go}>
          Start
        </button>
        <button type="button" className="dbtn link" id="runNow" onClick={runNow}>
          Prepare the report with the records already fetched
        </button>
      </div>
      <DocStatus status={st} />
    </Modal>
  );
}
