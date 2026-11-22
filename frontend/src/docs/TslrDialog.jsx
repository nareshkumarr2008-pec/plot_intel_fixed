// TSLR extract (urban: town survey land register, OTP). Was openTslr() in docs.js.
// The map has no ward / block for town plots, so the fetcher fills what it can and returns the portal's own
// list whenever it needs a choice (town, ward, block, survey, sub-division).
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { useStore } from "../store/useStore.js";
import { Modal, DocStatus, useDocStatus } from "./Modal.jsx";
import { ParcelLine, checkFetcher, subFor, rememberSub } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { AregResult } from "./PattaResult.jsx";
import { tslrBody, tslrFacts, isMobile, isOtp } from "./eservices.logic.js";

const readMobile = () => {
  try {
    return localStorage.getItem("lv_mobile") || "";
  } catch {
    return ""; // storage off
  }
};
const saveMobile = (m) => {
  try {
    localStorage.setItem("lv_mobile", m);
  } catch {
    /* storage off */
  }
};

export default function TslrDialog({ forReport = false }) {
  const [p] = useState(() => useStore.getState().parcel);
  const chain = useStore((s) => s.chain);
  const st = useDocStatus();
  const [rich, setRich] = useState(null);
  const [vals, setVals] = useState(() => ({
    town: p?.village ?? "",
    ward: "",
    block: "",
    survey: p?.survey_no == null ? "" : String(p.survey_no),
    sub: subFor(p),
    mobile: readMobile(),
    otp: "",
  }));
  const vref = useRef(vals);
  const setV = (k, v) => {
    vref.current = { ...vref.current, [k]: v };
    setVals(vref.current);
  };
  const [choose, setChoose] = useState(null); // {r, value}: the portal asks for a choice
  const [hint, setHint] = useState(null); // "Filled: ..." entries
  const [mobBox, setMobBox] = useState(false);
  const [fillOff, setFillOff] = useState(false);
  const [otpShown, setOtpShown] = useState(false);
  const [otpLabel, setOtpLabel] = useState("Get OTP");
  const [result, setResult] = useState(null);

  const alive = useRef(false);
  const started = useRef(false);
  const sid = useRef(null);
  const timer = useRef(null);
  const otpInput = useRef(null);
  const [otpFocus, setOtpFocus] = useState(0);

  const S = {
    busy: (m) => alive.current && (setRich(null), st.busy(m)),
    err: (m) => alive.current && (setRich(null), st.err(m)),
    ok: (m) => alive.current && (setRich(null), st.ok(m)),
    rich: (node) => alive.current && (st.clear(), setRich(node)),
    // legacy busy(false): clears the status and re-enables every control (including "Fill the TSLR form")
    unbusy: () => alive.current && (setRich(null), st.clear(), setFillOff(false)),
  };

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      clearTimeout(timer.current); // closing the dialog stops the "next step" timer
    };
  }, []);
  useEffect(() => {
    if (otpFocus) otpInput.current?.focus();
  }, [otpFocus]);

  const handle = (r) => {
    S.unbusy();
    if (!alive.current) return;
    if (r.session_id) sid.current = r.session_id;
    if (r.status === "choose" || r.status === "need") {
      setChoose({ r, value: r.status === "choose" ? (r.options?.[0]?.value ?? "") : "" });
      return;
    }
    const entries = Object.entries(r.picked || {});
    setChoose(null);
    setHint(entries.length ? entries : null);
    if (r.status === "filled") {
      setMobBox(true);
      setFillOff(true);
      S.ok("TSLR form filled. Press Get OTP.");
      if (forReport && isMobile(vref.current.mobile)) onOtp(); // land report: send the OTP straight away
    }
    if (r.status === "otp_sent") {
      setOtpShown(true);
      setOtpFocus((n) => n + 1);
      setOtpLabel("Resend OTP");
      S.rich(
        r.otp_confirmed === false ? (
          <>
            <span className="derr">eservices did not confirm that the OTP was sent.</span> Wait 2–3 minutes; if no SMS
            comes, this number has probably reached eservices' OTP limit for today. Try later or use another number.
          </>
        ) : (
          <>
            {r.otp_message ? `eservices: “${r.otp_message}”. ` : ""}OTP requested. It can take 1–3 minutes; enter it
            within 5 minutes.
          </>
        ),
      );
    }
  };

  const onPick = async () => {
    const { r, value } = choose;
    S.busy(`Choosing the ${r.label}…`);
    try {
      handle(await api("/api/docs/tslr/choose", { session_id: sid.current, field: r.field, value }));
    } catch (e) {
      S.unbusy();
      S.err(e.message);
    }
  };

  const onFill = async () => {
    S.busy("Opening eservices.tn.gov.in and filling district / taluk / town…");
    try {
      await checkFetcher();
      handle(await api("/api/docs/tslr/start-search", tslrBody(p, vref.current)));
    } catch (e) {
      S.unbusy();
      S.err(e.message);
    }
  };

  const onOtp = async () => {
    const mob = vref.current.mobile.trim();
    if (!isMobile(mob)) return S.err("Enter a 10-digit mobile number.");
    saveMobile(mob);
    S.busy("Requesting OTP…");
    try {
      const res = await api("/api/docs/tslr/send-otp", { session_id: sid.current, mobile_no: mob });
      handle({ ...res, status: "otp_sent" });
    } catch (e) {
      S.unbusy();
      S.err(e.message);
    }
  };

  const onOtpGo = async () => {
    const otp = vref.current.otp.trim();
    if (!isOtp(otp)) return S.err("Enter the OTP.");
    S.busy("Submitting OTP and reading the TSLR extract…");
    try {
      const r = await api("/api/docs/tslr/submit-otp", { session_id: sid.current, otp_text: otp });
      S.unbusy();
      if (alive.current) setOtpShown(false);
      if (r.status !== "success") return S.err(r.message || "No record found. Start again.");
      S.ok(`TSLR extract fetched from eservices.tn.gov.in · ${new Date().toLocaleString()}`);
      const store = useStore.getState();
      rememberSub(p, (r.picked || {}).subdiv_no || vref.current.sub);
      // In towns the TSLR is the title record, so it fills the Patta slot of the report (unless a Patta is already there)
      store.setFact(p, tslrFacts(r, useStore.getState().getFacts(p), new Date().toISOString()));
      if (alive.current) setResult({ r, sid: sid.current });
      if (forReport && useStore.getState().chain) {
        S.rich(<span className="dok">TSLR read. Next step…</span>);
        timer.current = setTimeout(() => advance(), 1200);
      }
    } catch (e) {
      S.unbusy();
      S.err(e.message);
    }
  };

  useEffect(() => {
    if (started.current || !p) return;
    started.current = true; // start straight away (once, even under StrictMode); only choices and the OTP need the person
    onFill();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p) return null;
  const inp = (name, props = {}) => ({
    value: vals[name],
    onChange: (e) => setV(name, e.target.value),
    ...props,
  });
  return (
    <Modal title="TSLR extract – town land" busy={st.isBusy}>
      <ParcelLine p={p} />
      {forReport && (
        <div className="rprun">
          <b>{stepLabel(chain)} · TSLR (town land record)</b> Pick ward / block if asked, then type the OTP; the next step
          starts by itself.{" "}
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
        For land inside a town or city (Chennai, municipalities). Leave ward / block empty if you don't know them; the
        portal's list will be shown to pick from.
      </div>
      <div className="dgrid3">
        <label>
          Town
          <input id="tTown" {...inp("town")} />
        </label>
        <label>
          Ward
          <input id="tWard" placeholder="pick from list" {...inp("ward")} />
        </label>
        <label>
          Block
          <input id="tBlock" placeholder="pick from list" {...inp("block")} />
        </label>
      </div>
      <div className="dgrid3">
        <label>
          Town survey no
          <input id="tS" {...inp("survey")} />
        </label>
        <label>
          Sub-div
          <input id="tSub" placeholder="- for none" {...inp("sub")} />
        </label>
        <span></span>
      </div>
      <button type="button" className="dbtn" id="tFill" disabled={fillOff} onClick={onFill}>
        Fill the TSLR form
      </button>
      <div id="tChoose">
        {choose ? (
          <div className="rprun">
            <b>Choose the {choose.r.label}</b> {choose.r.given ? `“${choose.r.given}” is not in the portal's list. ` : ""}
            Pick it from eservices' own list:
            <div className="drow">
              {choose.r.status === "choose" ? (
                <select
                  id="tPick"
                  value={choose.value}
                  onChange={(e) => setChoose({ ...choose, value: e.target.value })}
                >
                  {choose.r.options.map((o, i) => (
                    <option key={o.value + ":" + i} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  id="tPick"
                  placeholder={choose.r.label}
                  value={choose.value}
                  onChange={(e) => setChoose({ ...choose, value: e.target.value })}
                />
              )}
              <button type="button" className="dbtn" id="tPickGo" onClick={onPick}>
                Continue
              </button>
            </div>
          </div>
        ) : hint ? (
          <div className="dhint">
            Filled:{" "}
            {hint.map(([k, v], i) => (
              <span key={k}>
                {i > 0 && " · "}
                {k.replace(/_no$/, "")}: <b>{String(v ?? "")}</b>
              </span>
            ))}
          </div>
        ) : null}
      </div>
      <div className="dgrid3" id="tMobBox" style={mobBox ? undefined : { display: "none" }}>
        <label>
          Mobile no (OTP goes here)
          <input
            id="xM"
            inputMode="numeric"
            maxLength={10}
            placeholder="10 digits"
            value={vals.mobile}
            onChange={(e) => setV("mobile", e.target.value)}
          />
        </label>
        <button type="button" className="dbtn" id="tOtp" onClick={onOtp}>
          {otpLabel}
        </button>
        <span></span>
      </div>
      <div id="xOtpBox" className="drow" style={otpShown ? undefined : { display: "none" }}>
        <label>
          OTP
          <input
            id="xOtp"
            ref={otpInput}
            inputMode="numeric"
            maxLength={6}
            placeholder="6 digits"
            value={vals.otp}
            onChange={(e) => setV("otp", e.target.value)}
          />
        </label>
        <button type="button" className="dbtn" id="xOtpGo" onClick={onOtpGo}>
          Submit OTP
        </button>
      </div>
      {rich ? (
        <div id="docStatus" className="dstatus" role="status">
          {rich}
        </div>
      ) : (
        <DocStatus status={st} />
      )}
      <div id="xResult">{result && <AregResult r={result.r} sid={result.sid} tslr />}</div>
    </Modal>
  );
}
