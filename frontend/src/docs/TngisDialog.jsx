// TNGIS GI Viewer: Patta + FMB + ULPIN + guideline value with your own login (one captcha per session, no OTP).
// Props: loginOnly (just log in, from the badge), forReport (a step of the land report run).
import { useContext, useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { DS } from "../lib/dataSource.js";
import { fmtWhen } from "../lib/format.js";
import { openReport } from "../report/openReport.js";
import { useStore } from "../store/useStore.js";
import { InlineModalContext, Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, RunBanner, checkFetcher, rememberSub, subFor } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { useLifetime } from "./useLifetime.js";
import { tngisFacts } from "./tngisLogic.js";
import { EservicesFallbackPrompt, TngisResult } from "./resultViews.jsx";
import CaptchaForm from "./parts/CaptchaForm.jsx";
import StatusBox from "./parts/StatusBox.jsx";
import TngisAuthPanel from "./TngisAuthPanel.jsx";

const setBadge = (on) => useStore.getState().setTngis({ configured: true, loggedIn: on });

/** save what the GI Viewer read, and the sub-division it found */
function saveTngis(p, r) {
  const { setFact } = useStore.getState();
  setFact(p, tngisFacts(r));
  if (r.land?.verdict) {
    setFact(p, "areg", { source: "tngis", when: new Date().toISOString(), land: r.land, fields: {} });
  }
  rememberSub(p, (r.info || {}).subdiv);
}

export default function TngisDialog({ loginOnly = false, forReport = false, recordKind = "" }) {
  const inline = useContext(InlineModalContext);
  // the plot this dialog was opened for (updates if the user enters a different survey number here)
  const [p, setP] = useState(() => (loginOnly ? null : useStore.getState().parcel));
  const [label] = useState(() => stepLabel(useStore.getState().chain));
  const st = useDocStatus();
  const [sv, setSv] = useState(() => (p?.survey_no == null ? "" : String(p.survey_no)));
  const [sd, setSd] = useState(() => (p ? subFor(p) : ""));
  const [cap, setCap] = useState(null); // {img, n}
  const [loggedIn, setLoggedIn] = useState(false);
  const [mobileHint, setMobileHint] = useState("");
  const [showChooser, setShowChooser] = useState(false);
  const [result, setResult] = useState(null); // lookup result
  const [failed, setFailed] = useState(false); // lookup threw: offer an upload
  const [nextMsg, setNextMsg] = useState(false);

  const { mounted: alive, later } = useLifetime();
  const capN = useRef(0);
  const started = useRef(false);
  const showCap = (img) => setCap({ img, n: ++capN.current });
  const inChain = () => !!useStore.getState().chain;
  const recordLabel = recordKind === "patta"
    ? "Patta / Chitta"
    : recordKind === "fmb"
      ? "FMB sketch"
      : recordKind === "areg"
        ? "A-Register"
        : "Patta + FMB";

  const lookup = async () => {
    const surveyNo = sv.trim() || p.survey_no;
    if (!surveyNo) return st.err("Enter a survey number.");
    let target = p;
    const baseInput = surveyNo.split("/")[0].trim().toUpperCase();
    const baseParcel = String(p?.survey_no ?? "").split("/")[0].trim().toUpperCase();
    if (baseInput && baseInput !== baseParcel && p?.lgd) {
      st.busy(`Locating survey ${surveyNo} in ${p.village || "the village"}…`);
      try {
        const found = await DS.findParcel(p.lgd, surveyNo);
        if (!alive.current) return;
        if (!found) {
          return st.err(`Survey ${surveyNo} was not found in ${p.village || "this village"} on the map.`);
        }
        target = found;
        setP(found);
        if (!inline) {
          const [plat, plng] = found.centroid || [];
          useStore.getState().selectParcel(found, plng, plat);
        }
      } catch (e) {
        if (alive.current) st.err(e.message);
        return;
      }
    }
    setFailed(false);
    st.busy(recordKind === "areg"
      ? "Opening this plot in the GI Viewer and reading the A-Register."
      : recordKind === "fmb"
        ? "Opening this plot in the GI Viewer and reading the FMB sketch."
        : recordKind === "patta"
          ? "Opening this plot in the GI Viewer and reading the Patta / Chitta."
          : "Opening this plot in the GI Viewer and reading the Patta, FMB and guideline value.");
    try {
      const r = await api("/api/docs/tngis/lookup", {
        survey_no: surveyNo,
        sub_division: sd.trim(),
        map_subdiv: String(target?.subdiv || "").trim(),
        lgd: String(target?.lgd || ""),
        record_kind: recordKind,
        district: target.district,
        taluk: target.taluk,
        village: target.village,
        directory_only: !!target.directoryOnly,
        lat: target.centroid?.[0] ?? null,
        lon: target.centroid?.[1] ?? null,
      });
      if (r.status === "need_login") {
        if (!alive.current) return;
        setBadge(false);
        if (r.message) st.err(r.message);
        return login();
      }
      saveTngis(target, r); // kept even when the dialog was closed meanwhile
      if (!alive.current) return;
      const res = { ...r, record_kind: r.record_kind || recordKind };
      setResult(res);
      const rk = String(res.record_kind || "").toLowerCase();
      if (rk === "fmb") {
        if (res.fmb_error && !res.fmb) {
          if (res.info?.survey_mismatch) st.clear();
          else st.err(res.fmb_error);
        } else {
          st.ok(`Read from the TNGIS GI Viewer · ${fmtWhen()}`);
        }
      } else if (rk === "areg") {
        if (res.patta_error && !res.land?.verdict && !(res.land_details_rows || []).length) {
          if (res.info?.survey_mismatch) st.clear();
          else st.err(res.patta_error);
        } else {
          st.ok(`Read from the TNGIS GI Viewer · ${fmtWhen()}`);
        }
      } else if (res.patta_error && !(res.owners || []).length) {
        if (res.info?.survey_mismatch) st.clear();
        else st.err(res.patta_error);
      } else if (!rk && res.fmb_error && !res.fmb) {
        st.err(res.fmb_error);
      } else {
        st.ok(`Read from the TNGIS GI Viewer · ${fmtWhen()}`);
      }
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
      setLoggedIn(true);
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

  const login = async (creds = null) => {
    st.busy("Opening the GI Viewer login…");
    try {
      const body = creds ? { mobile: creds.mobile, password: creds.password } : {};
      const r = await api("/api/docs/tngis/login", body);
      if (!alive.current) return;
      if (r.status === "logged_in") {
        setLoggedIn(true);
        setShowChooser(false);
        setBadge(true);
        if (loginOnly) {
          st.ok("Already logged in.");
          later(() => useStore.getState().closeDialog(), 900);
          return;
        }
        if (forReport) return lookup();
        return st.ok(`GI Viewer session is ready. Review Survey number / Sub-division above and click Fetch ${recordLabel}.`);
      }
      setShowChooser(false);
      st.clear();
      showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const switchAccount = async () => {
    st.busy("Signing out of current GI Viewer session…");
    try {
      await api("/api/docs/tngis/logout", {});
    } catch {
      /* ignore logout errors */
    }
    if (!alive.current) return;
    setLoggedIn(false);
    setBadge(false);
    setCap(null);
    setResult(null);
    setShowChooser(true);
    st.clear();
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
        setMobileHint(s.mobile_hint || "");
        if (s.logged_in && !loginOnly) {
          setLoggedIn(true);
          setBadge(true);
          if (forReport) lookup();
          else st.ok(`Plot details loaded. Review Survey number / Sub-division and click Fetch ${recordLabel}.`);
        } else if (s.has_env_creds && !loginOnly) {
          login();
        } else if (s.logged_in && loginOnly) {
          setLoggedIn(true);
          setBadge(true);
          setShowChooser(true);
          st.ok(`Signed in to Tamil Nilam${s.mobile_hint ? ` (${s.mobile_hint})` : ""}.`);
        } else {
          setShowChooser(true);
          st.clear();
        }
      } catch (e) {
        if (alive.current) st.err(e.message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p && !loginOnly) return null;

  const toUpload = () => {
    const s = useStore.getState();
    s.closeDialog({ byUser: true });
    s.openDialog("upload", {});
  };

  const toEservicesPatta = () => {
    const s = useStore.getState();
    s.closeDialog({ byUser: true });
    s.openDialog("eservices", { kind: "patta", ...(forReport ? { forReport: true } : {}) });
  };

  return (
    <Modal
      title={loginOnly ? "Log in to TNGIS GI Viewer" : `${recordLabel} from TNGIS GI Viewer`}
      busy={st.isBusy}
    >
      {p && <ParcelLine p={p} />}
      {forReport && (
        <RunBanner label={`${label} · TNGIS GI Viewer`} onSkip={advance}>
          Log in once with the captcha. The Patta, FMB and ULPIN are then read without an OTP.
        </RunBanner>
      )}
      <div className="dhint">
        {loggedIn
          ? `Signed in to Tamil Nilam – GI Viewer${mobileHint ? ` (${mobileHint})` : ""}. `
          : "Sign in with your Tamil Nilam – GI Viewer account (Existing User or New User). "}
        {(loggedIn || cap) && (
          <button type="button" className="linkbtn" id="gSwitchAccount" onClick={switchAccount}>
            Switch account / New user
          </button>
        )}
      </div>
      {showChooser && !cap && (
        <TngisAuthPanel
          onSubmitCreds={(mobile, password) => {
            setMobileHint(`${mobile.slice(0, 2)}••••••${mobile.slice(-2)}`);
            login({ mobile, password });
          }}
        />
      )}
      {!loginOnly && (
        <>
          <div className="dgrid-tngis">
            <label>
              Survey number
              <input id="gSv" value={sv} onChange={(e) => setSv(e.target.value)} />
            </label>
            <label>
              Sub-division
              <input id="gSd" placeholder="If any" value={sd} onChange={(e) => setSd(e.target.value)} />
            </label>
            <div className="dgrid-actions">
              {loggedIn && (
                <button type="button" className="dbtn" id="gFetch" onClick={lookup}>
                  Fetch {recordLabel}
                </button>
              )}
              {(recordKind === "patta" || !recordKind) && (
                <button type="button" className="dbtn ghost" id="gEservices" onClick={toEservicesPatta}>
                  Signed PDF (eservices)
                </button>
              )}
            </div>
          </div>
        </>
      )}
      <div id="gCap">
        {cap && (
          <CaptchaForm
            key={cap.n}
            img={cap.img}
            label="GI Viewer captcha"
            maxLength={10}
            width={130}
            submitText="Log in"
            onNew={onNew}
            onGo={onGo}
          />
        )}
      </div>
      {nextMsg ? (
        <StatusBox>
          <span className="dok">TNGIS GI Viewer done. Opening the next step…</span>
        </StatusBox>
      ) : (
        <DocStatus status={st} />
      )}
      <div id="xResult">
        {result && (
          <>
            <TngisResult
              r={result}
              p={p}
              statusError={st.kind === "err" ? st.msg : ""}
              onOpenEservices={toEservicesPatta}
            />
            <div className="ecbtns">
              <button
                type="button"
                className="dbtn"
                onClick={() => {
                  if (p && p.id !== useStore.getState().parcel?.id) {
                    const [plat, plng] = p.centroid || [];
                    useStore.getState().selectParcel(p, plng, plat);
                  }
                  useStore.getState().closeDialog({ byUser: true });
                  openReport({ force: true });
                }}
              >
                Prepare land report
              </button>
            </div>
          </>
        )}
        {failed && (
          <EservicesFallbackPrompt
            title="Patta / FMB could not be fetched from the GI Viewer."
            onOpenEservices={toEservicesPatta}
            onUpload={toUpload}
          />
        )}
      </div>
    </Modal>
  );
}
