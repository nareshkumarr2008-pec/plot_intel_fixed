// TNGIS GI Viewer: Patta + FMB + ULPIN + guideline value with your own login (one captcha per session, no OTP).
// Props: loginOnly (just log in, from the badge), forReport (a step of the land report run).
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, ReportButton, checkFetcher, rememberSub, subFor } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { tngisFacts } from "./tngisLogic.js";
import { TngisResult } from "./resultViews.jsx";

const setBadge = (on) => useStore.getState().setTngis({ configured: true, loggedIn: on });

/** a fact patch -> the plot's facts, then the sub-division the GI Viewer found (legacy saveTngis) */
function saveTngis(p, r) {
  const { setFact } = useStore.getState();
  setFact(p, tngisFacts(r));
  rememberSub(p, (r.info || {}).subdiv);
}

function CaptchaForm({ img, onNew, onGo }) {
  const [txt, setTxt] = useState("");
  return (
    <div className="drow">
      <img src={img} alt="captcha" style={{ height: 44, border: "1px solid var(--line)", background: "#fff" }} />{" "}
      <a
        href="#"
        className="dhint"
        onClick={(ev) => {
          ev.preventDefault();
          onNew();
        }}
      >
        new captcha
      </a>{" "}
      <label>
        GI Viewer captcha
        <input
          autoFocus
          autoComplete="off"
          maxLength={10}
          style={{ width: 130 }}
          value={txt}
          onChange={(e) => setTxt(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onGo(txt)}
        />
      </label>{" "}
      <button type="button" className="dbtn" onClick={() => onGo(txt)}>
        Log in
      </button>
    </div>
  );
}

export default function TngisDialog({ loginOnly = false, forReport = false }) {
  // the plot this dialog was opened for (stays fixed while the dialog is open)
  const [p] = useState(() => (loginOnly ? null : useStore.getState().parcel));
  const [label] = useState(() => stepLabel(useStore.getState().chain));
  const st = useDocStatus();
  const [cap, setCap] = useState(null); // {img, n}
  const [result, setResult] = useState(null); // lookup result
  const [failed, setFailed] = useState(false); // lookup threw: offer the eservices / upload fallbacks
  const [nextMsg, setNextMsg] = useState(false);

  const alive = useRef(false);
  const timers = useRef([]);
  const capN = useRef(0);
  const started = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      timers.current.forEach(clearTimeout);
      timers.current = [];
    };
  }, []);
  const later = (fn, ms) => timers.current.push(setTimeout(fn, ms));
  const showCap = (img) => setCap({ img, n: ++capN.current });
  const inChain = () => !!useStore.getState().chain;

  const lookup = async () => {
    st.busy("Opening this plot in the GI Viewer and reading Patta, FMB and guideline value… (about 30 s)");
    try {
      const r = await api("/api/docs/tngis/lookup", {
        survey_no: p.survey_no,
        sub_division: subFor(p),
        district: p.district,
        taluk: p.taluk,
        village: p.village,
        lat: p.centroid?.[0] ?? null,
        lon: p.centroid?.[1] ?? null,
      });
      if (r.status === "need_login") {
        if (!alive.current) return;
        setBadge(false);
        if (r.message) st.err(r.message);
        return login();
      }
      saveTngis(p, r); // keep what was read even if the dialog was closed meanwhile
      if (!alive.current) return;
      setResult(r);
      st.ok(`Read from TNGIS GI Viewer · ${new Date().toLocaleString()}`);
      if (forReport && inChain()) {
        setNextMsg(true);
        later(() => advance(), 1200);
      }
    } catch (e) {
      if (!alive.current) return;
      st.err(e.message);
      setResult(null);
      setFailed(true);
    }
  };

  const onGo = async (text) => {
    const t = text.trim();
    if (!t) return st.err("Type the captcha.");
    st.busy("Logging in to the GI Viewer…");
    try {
      const r = await api("/api/docs/tngis/submit-login", { captcha_text: t });
      if (!alive.current) return;
      if (r.status !== "logged_in") {
        st.err(r.message || "Login failed.");
        if (r.captcha_image_base64) showCap(r.captcha_image_base64);
        return;
      }
      setCap(null);
      setBadge(true);
      if (loginOnly) {
        st.ok("Logged in to the GI Viewer. Patta and FMB will now be read without an OTP.");
        later(() => useStore.getState().closeDialog(), 1200);
        return;
      }
      lookup();
    } catch (e) {
      if (!alive.current) return;
      st.err(e.message);
    }
  };

  const onNew = async () => {
    try {
      const r = await api("/api/docs/tngis/captcha", {});
      if (alive.current) showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const login = async () => {
    st.busy("Opening the GI Viewer login…");
    try {
      const r = await api("/api/docs/tngis/login", {});
      if (!alive.current) return;
      if (r.status === "logged_in") {
        setBadge(true);
        if (loginOnly) {
          st.ok("Already logged in.");
          later(() => useStore.getState().closeDialog(), 900);
          return;
        }
        return lookup();
      }
      st.clear();
      showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (!p && !loginOnly) {
      useStore.getState().closeDialog();
      return;
    }
    (async () => {
      try {
        await checkFetcher();
        const s = await api("/api/docs/tngis/status");
        if (!alive.current) return;
        if (!s.configured)
          return st.err("Add GIS_MOBILE and GIS_PASSWORD (your GI Viewer login) to fetcher/.env and restart the fetcher.");
        if (s.logged_in && !loginOnly) lookup();
        else login();
      } catch (e) {
        if (alive.current) st.err(e.message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p && !loginOnly) return null;

  const skip = (ev) => {
    ev.preventDefault();
    advance();
  };
  const toEservices = () => {
    const s = useStore.getState();
    s.closeDialog();
    s.openDialog("eservices", { kind: "patta", forReport: !!(forReport && s.chain) });
  };
  const toUpload = () => {
    const s = useStore.getState();
    s.closeDialog({ byUser: true });
    s.openDialog("upload", {});
  };

  return (
    <Modal
      title={loginOnly ? "Log in to TNGIS GI Viewer" : "Patta + FMB from TNGIS GI Viewer"}
      busy={st.isBusy}
    >
      {p && <ParcelLine p={p} />}
      {forReport && (
        <div className="rprun">
          <b>{label} · TNGIS GI Viewer</b> Log in once (captcha); the Patta, FMB and ULPIN are read without an OTP.{" "}
          <a href="#" id="xSkip" onClick={skip}>
            Skip this step
          </a>
        </div>
      )}
      <div className="dhint">
        Uses your Tamil Nilam – GI Viewer account (set GIS_MOBILE and GIS_PASSWORD in fetcher/.env). One login works for
        many plots.
      </div>
      <div id="gCap">{cap && <CaptchaForm key={cap.n} img={cap.img} onNew={onNew} onGo={onGo} />}</div>
      {nextMsg ? (
        <div id="docStatus" className="dstatus">
          <span className="dok">TNGIS done. Next step…</span>
        </div>
      ) : (
        <DocStatus status={st} />
      )}
      <div id="xResult">
        {result && (
          <>
            <TngisResult r={result} />
            <div className="ecbtns">
              <ReportButton />
            </div>
          </>
        )}
        {failed && (
          <div className="rprun">
            <b>GI Viewer didn't work for this plot.</b> Use eservices instead (1 OTP), or upload the Patta.
            <div className="ecbtns">
              <button type="button" className="dbtn" id="gFallback" onClick={toEservices}>
                Patta from eservices (OTP)
              </button>{" "}
              <button type="button" className="dbtn link" id="gUp" onClick={toUpload}>
                Upload EC / Patta
              </button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
