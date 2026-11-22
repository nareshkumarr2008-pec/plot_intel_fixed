// "Land report - what to fetch" (legacy runReport()): tick the online checks, Start -> the chain runs them one
// dialog after another (docs/chain.js), then the report. The choice is remembered in localStorage (RUN_KEY).
import { useEffect, useState } from "react";
import { useStore, useFacts } from "../store/useStore.js";
import { openReport } from "../report/openReport.js";
import { Modal, DocStatus, useDocStatus } from "./Modal.jsx";
import { ParcelLine } from "./shared.jsx";
import { STEP_INFO, RUN_KEY, isUrban, ecDone, startChain } from "./chain.js";

const readSaved = () => {
  try {
    return JSON.parse(localStorage.getItem(RUN_KEY) || "{}");
  } catch {
    return {}; // storage off
  }
};

export default function RunReportDialog() {
  const p = useStore((s) => s.parcel);
  const F = useFacts(p);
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

  const urban = isUrban(p);
  const done = {
    ec: ecDone(F, p),
    waqf: !!F.waqf,
    patta: !!F.patta,
    areg: !!F.areg,
    tslr: !!(F.tslr || (urban && F.patta)),
    tngis: !!F.tngis,
    gv: !!(F.guideline?.status === "success" || F.tngis?.guideline),
  };
  const offered = urban
    ? ["ec", "tngis", "gv", "tslr", "waqf"]
    : ["ec", "tngis", "gv", "patta", "areg", "waqf"];
  const on = (k) => (k in picks ? picks[k] : k in saved ? saved[k] : STEP_INFO[k][3]);

  const runNow = () => {
    useStore.getState().closeDialog({ byUser: true }); // chain = null
    openReport({ force: true });
  };
  const forget = (e) => {
    e.preventDefault();
    useStore.getState().forgetFacts(p);
    setPicks({}); // the legacy re-opened the dialog: ticks go back to the saved choice
  };
  const go = () => {
    const pick = {};
    offered.forEach((k) => {
      if (!done[k]) pick[k] = on(k); // disabled (already fetched) boxes are not stored
    });
    try {
      localStorage.setItem(RUN_KEY, JSON.stringify({ ...saved, ...pick }));
    } catch {
      /* storage off */
    }
    startChain(offered.filter((k) => !done[k] && pick[k]));
  };

  return (
    <Modal title="Land report – what to fetch" busy={st.isBusy}>
      <ParcelLine p={p} />
      <div className="dhint">
        Instant, from the map (always included): survey details, road widening, water body, groundwater, HT power
        line, burial ground.
      </div>
      <div className="rprun">
        <b>Online checks</b> Untick anything you don't want now. Each one asks you for a captcha or an OTP.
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
                  {done[k] && (
                    <>
                      {" "}
                      <span className="dok">
                        {F._saved ? "saved " + new Date(F._saved).toLocaleDateString() : "already fetched"}
                      </span>
                    </>
                  )}
                </span>
              </label>
            );
          })}
        </div>
        {F._saved ? (
          <div className="dhint">
            Records for this survey were saved on {new Date(F._saved).toLocaleString()} and are reused (no new OTP).{" "}
            <a href="#" id="runForget" onClick={forget}>
              Forget them and fetch fresh
            </a>
          </div>
        ) : null}
        <div className="dhint">
          eservices (Patta, A-Register, TSLR) allows only a few OTPs per mobile number a day. You can also upload a
          Patta you already have with “Upload EC / Patta”.
        </div>
      </div>
      <div className="ecbtns">
        <button type="button" className="dbtn" id="runGo" onClick={go}>
          Start
        </button>
        <button type="button" className="dbtn link" id="runNow" onClick={runNow}>
          Make the report now with what we have
        </button>
      </div>
      <DocStatus status={st} />
    </Modal>
  );
}
