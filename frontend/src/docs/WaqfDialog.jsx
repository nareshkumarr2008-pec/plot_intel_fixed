// Waqf land check on tnwb.tn.gov.in (captcha typed by the person). Props: forReport.
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, ReportButton, checkFetcher } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { WaqfResult } from "./resultViews.jsx";

function CaptchaForm({ img, onNew, onGo }) {
  const [txt, setTxt] = useState("");
  return (
    <>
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
        Captcha
        <input
          autoFocus
          autoComplete="off"
          maxLength={8}
          style={{ width: 120 }}
          value={txt}
          onChange={(e) => setTxt(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && onGo(txt)}
        />
      </label>{" "}
      <button type="button" className="dbtn" onClick={() => onGo(txt)}>
        Search Waqf lands
      </button>
    </>
  );
}

export default function WaqfDialog({ forReport = false }) {
  const [p] = useState(() => useStore.getState().parcel);
  const [label] = useState(() => stepLabel(useStore.getState().chain));
  const st = useDocStatus();
  // wCap area: "opening" (spinner) -> {img, n} (captcha form) -> null (nothing)
  const [cap, setCap] = useState("opening");
  const [result, setResult] = useState(null);
  const [nextMsg, setNextMsg] = useState(false);
  const sid = useRef(null);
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

  const showCap = (img) => setCap({ img, n: ++capN.current });

  const onNew = async () => {
    try {
      const r = await api("/api/docs/waqf/captcha", { session_id: sid.current });
      if (alive.current) showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const onGo = async (text) => {
    const txt = text.trim();
    if (!txt) return st.err("Type the captcha.");
    st.busy("Searching the Waqf Lands List and reading each institution's lands… (can take a minute)");
    try {
      const r = await api("/api/docs/waqf/search", { session_id: sid.current, captcha_text: txt });
      if (!alive.current) return;
      if (r.status === "captcha_wrong") {
        st.err(r.message);
        return showCap(r.captcha_image_base64);
      }
      setCap(null);
      useStore.getState().setFact(p, "waqf", { when: new Date().toISOString(), ...r });
      setResult(r);
      st.ok(`Checked on tnwb.tn.gov.in · ${new Date().toLocaleString()}`);
      if (forReport && useStore.getState().chain) {
        setNextMsg(true);
        timers.current.push(setTimeout(() => advance(), 1200));
      }
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (!p) {
      useStore.getState().closeDialog();
      return;
    }
    const rc = p.rev_codes || {};
    (async () => {
      try {
        await checkFetcher();
        const r = await api("/api/docs/waqf/start", {
          district: p.district,
          taluk: p.taluk,
          village: p.village,
          district_code: rc.district || "",
          taluk_code: rc.taluk || "",
          village_code: rc.village || "",
          survey_no: p.survey_no,
          sub_division: p.subdiv || "",
        });
        if (!alive.current) return;
        sid.current = r.session_id;
        showCap(r.captcha_image_base64);
      } catch (e) {
        if (!alive.current) return;
        setCap(null);
        st.err(e.message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p) return null;

  return (
    <Modal title="Waqf land check" busy={st.isBusy}>
      <ParcelLine p={p} />
      {forReport && (
        <div className="rprun">
          <b>{label} · Waqf Board lands</b> Type the captcha; the next step starts by itself.{" "}
          <a
            href="#"
            id="xSkip"
            onClick={(ev) => {
              ev.preventDefault();
              advance();
            }}
          >
            Skip this step
          </a>
        </div>
      )}
      <div className="dhint">
        Searches the Tamil Nadu Waqf Board's Waqf Lands List for this survey number in this village.
      </div>
      <div id="wCap" className="drow">
        {cap === "opening" && (
          <>
            <span className="spin" /> Opening tnwb.tn.gov.in…
          </>
        )}
        {cap && cap !== "opening" && <CaptchaForm key={cap.n} img={cap.img} onNew={onNew} onGo={onGo} />}
      </div>
      {nextMsg ? (
        <div id="docStatus" className="dstatus">
          <span className="dok">Waqf check done. Next step…</span>
        </div>
      ) : (
        <DocStatus status={st} />
      )}
      <div id="xResult">
        {result && (
          <>
            <WaqfResult r={result} />
            <div className="ecbtns">
              <ReportButton />
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
