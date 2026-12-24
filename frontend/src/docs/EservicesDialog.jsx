// Patta / Chitta, FMB sketch and A-Register (eservices.tn.gov.in, OTP). The form is filled on eservices as soon as
// the dialog opens; the person types the mobile number, then the OTP, and the record is saved to the plot's facts.
import { useState } from "react";
import { useStore } from "../store/useStore.js";
import { Modal, DocStatus } from "./Modal.jsx";
import { ParcelLine } from "./shared.jsx";
import { useEservicesFlow } from "./eservices/useEservicesFlow.js";
import EservicesLocation from "./eservices/EservicesLocation.jsx";
import EservicesRunBanner from "./eservices/EservicesRunBanner.jsx";
import SearchByRadios from "./eservices/SearchByRadios.jsx";
import SurveyBox from "./eservices/SurveyBox.jsx";
import PattaBox from "./eservices/PattaBox.jsx";
import MobileRow from "./eservices/MobileRow.jsx";
import OtpBox from "./eservices/OtpBox.jsx";
import CaptchaBox from "./eservices/CaptchaBox.jsx";
import RichStatus from "./eservices/RichStatus.jsx";
import EservicesResult from "./eservices/EservicesResult.jsx";
import PattaPortalFlow from "./eservices/PattaPortalFlow.jsx";

export default function EservicesDialog({ kind = "patta", forReport = false }) {
  const [p] = useState(() => useStore.getState().parcel);
  if (kind === "patta") return <PattaPortalFlow p={p} forReport={forReport} />;
  return <AutomationEservicesDialog p={p} kind={kind} forReport={forReport} />;
}

function AutomationEservicesDialog({ p, kind, forReport }) {
  const chain = useStore((s) => s.chain);
  const f = useEservicesFlow({ p, kind, forReport });
  const { isFmb, isAreg, surveyOnly, st, vals } = f;

  if (!p) return null;
  const title = isFmb ? "FMB sketch" : isAreg ? "A-Register: land type" : "Patta / Chitta";
  const bySurvey = vals.by === "survey" || surveyOnly;
  return (
    <Modal title={title} busy={f.locking}>
      <ParcelLine p={p} />
      <EservicesLocation p={p} />
      {forReport && <EservicesRunBanner chain={chain} isAreg={isAreg} />}
      {isAreg && (
        <div className="dhint">
          The A-Register shows whether this survey is private (ryotwari) land or government, temple, water-body or
          poramboke land.
        </div>
      )}
      {!f.urbanOnly && (
        <>
          {!surveyOnly && <SearchByRadios by={vals.by} setV={f.setV} resetPortalSession={f.resetPortalSession} />}
          <SurveyBox show={bySurvey} surveyOnly={surveyOnly} changeProps={f.changeProps} />
          <PattaBox show={!bySurvey} changeProps={f.changeProps} />
          <MobileRow value={vals.mobile} onChange={(v) => f.setV("mobile", v)} onEnter={() => !st.isBusy && f.onGo()} />
          <div className="drow">
            <button type="button" className="dbtn" id="xGo" disabled={f.humanVerify} onClick={f.onGo}>
              {f.goLabel}
            </button>
            {!surveyOnly && (
              <button type="button" className="dbtn ghost" id="xVerify" disabled={f.humanVerify} onClick={f.onFillAndVerify}>
                Fill &amp; Verify
              </button>
            )}
            <button type="button" className="dbtn ghost" id="xRefresh" onClick={f.onRefresh}>
              {f.humanVerify ? "Cancel / Restart" : "Refresh"}
            </button>
          </div>
          <OtpBox
            shown={f.otpShown}
            value={vals.otp}
            onChange={(v) => f.setV("otp", v)}
            inputRef={f.otpInput}
            onSubmit={f.onOtpGo}
          />
          <CaptchaBox
            img={f.captchaImg}
            value={f.captchaText}
            onChange={f.setCaptchaText}
            inputRef={f.capInput}
            onSubmit={f.onCaptchaGo}
          />
        </>
      )}
      {f.rich ? <RichStatus rich={f.rich} onPickSub={f.onPickSub} /> : <DocStatus status={st} />}
      <EservicesResult result={f.result} isFmb={isFmb} isAreg={isAreg} p={p} />
    </Modal>
  );
}
