// Tamil Nilam - GI Viewer account chooser (Existing User sign-in or interactive New User registration).
import { useState } from "react";
import TngisRegisterWizard from "./TngisRegisterWizard.jsx";

const TNGIS_URL = "https://tngis.tn.gov.in/apps/gi_viewer/index.html";

export default function TngisAuthPanel({ onSubmitCreds }) {
  const [tab, setTab] = useState("existing"); // "existing" | "new"
  const [mob, setMob] = useState("");
  const [pwd, setPwd] = useState("");
  const [err, setErr] = useState("");

  const submitExisting = (e) => {
    e.preventDefault();
    const m = mob.trim();
    if (!/^\d{10}$/.test(m)) return setErr("Enter a valid 10-digit mobile number.");
    if (!pwd) return setErr("Enter your Tamil Nilam password.");
    setErr("");
    onSubmitCreds(m, pwd);
  };

  return (
    <div className="rprun" id="tngisAuthPanel">
      <b>Tamil Nilam – GI Viewer</b>
      <div className="dhint" style={{ marginTop: 4 }}>
        Tamil Nilam is available to registered users (registration is free). Choose how you would like to continue:
      </div>
      <div className="drow" style={{ marginTop: 8 }}>
        <button
          type="button"
          id="gModeExisting"
          className={`dbtn ${tab === "existing" ? "" : "ghost"}`}
          onClick={() => setTab("existing")}
        >
          Existing User
        </button>
        <button
          type="button"
          id="gModeNew"
          className={`dbtn ${tab === "new" ? "" : "ghost"}`}
          onClick={() => setTab("new")}
        >
          New User
        </button>
      </div>

      {tab === "existing" ? (
        <form onSubmit={submitExisting} style={{ marginTop: 10 }}>
          <div className="dgrid3">
            <label>
              Mobile number
              <input
                id="gMob"
                type="tel"
                inputMode="numeric"
                maxLength={10}
                placeholder="10-digit mobile"
                value={mob}
                onChange={(e) => setMob(e.target.value)}
              />
            </label>
            <label>
              Password
              <input
                id="gPwd"
                type="password"
                placeholder="GI Viewer password"
                value={pwd}
                onChange={(e) => setPwd(e.target.value)}
              />
            </label>
            <div style={{ display: "flex", alignItems: "flex-end" }}>
              <button type="submit" className="dbtn" id="gCredsGo" style={{ marginTop: 0 }}>
                Sign in
              </button>
            </div>
          </div>
          {err && (
            <div className="dstatus" style={{ marginTop: 6 }}>
              <span className="derr">{err}</span>
            </div>
          )}
        </form>
      ) : (
        <div style={{ marginTop: 10 }}>
          <TngisRegisterWizard
            onRegistered={(m, p) => {
              setMob(m);
              setPwd(p);
              onSubmitCreds(m, p);
            }}
            onSwitchExisting={() => setTab("existing")}
          />
          <div className="dhint" style={{ marginTop: 8 }}>
            Prefer the official site?{" "}
            <a id="gRegisterLink" href={TNGIS_URL} target="_blank" rel="noreferrer">
              Open Tamil Nilam in a new tab
            </a>
          </div>
        </div>
      )}
    </div>
  );
}
