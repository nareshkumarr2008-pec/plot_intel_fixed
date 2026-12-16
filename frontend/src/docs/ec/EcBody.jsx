// The EC dialog for a known plot `p`.
import { useStore } from "../../store/useStore.js";
import { Modal, DocStatus } from "../Modal.jsx";
import { ParcelLine } from "../shared.jsx";
import { useEcFlow } from "./useEcFlow.js";
import EcLocationRow from "./EcLocationRow.jsx";
import EcRunBanner from "./EcRunBanner.jsx";
import EcHint from "./EcHint.jsx";
import EcAlts from "./EcAlts.jsx";
import EcPeriodRow from "./EcPeriodRow.jsx";
import CaptchaBox from "./CaptchaBox.jsx";
import EcResult from "./EcResult.jsx";
import { surveyLabel } from "../../report/logic/plot.js";

export default function EcBody({ p, forReport, parcel: parcelProp, facts, onFacts, others = [] }) {
  const chain = useStore((s) => s.chain);
  const { mode, chooseAuto, chooseManual, st, loc, search, skip, goUpload } = useEcFlow({
    p,
    forReport,
    parcel: parcelProp,
    facts,
    onFacts,
    others,
  });
  return (
    <Modal title="Encumbrance Certificate (EC)" busy={st.isBusy}>
      <ParcelLine p={p} />
      {others.length ? (
        <div className="dhint" id="eJoint">
          One EC for {others.length + 1} surveys: S.No. {surveyLabel(p)} and {others.map((q) => "S.No. " + surveyLabel(q)).join(", ")} are
          searched together with one captcha, and each gets the EC and its loan check.
        </div>
      ) : null}
      <div className="ecmode" role="group" aria-label="Selection mode">
        <span className="ecmode-lbl">
          {mode === "ask" ? "Choose how to select office & village:" : "Selection mode:"}
        </span>
        <button
          type="button"
          id="eModeAuto"
          className={`ecmode-btn${mode === "auto" ? " on" : ""}`}
          onClick={chooseAuto}
        >
          Auto-detect (Automation)
        </button>
        <button
          type="button"
          id="eModeManual"
          className={`ecmode-btn${mode === "manual" ? " on" : ""}`}
          onClick={chooseManual}
        >
          Manual selection
        </button>
      </div>
      <EcLocationRow
        H={loc.H}
        dists={loc.dists}
        sros={loc.sros}
        villages={loc.villages}
        sel={loc.sel}
        auto={loc.auto}
        onZone={loc.onZone}
        onDistrict={loc.onDistrict}
        onSro={loc.onSro}
        onVillage={loc.onVillage}
      />
      {forReport && <EcRunBanner chain={chain} parcelProp={parcelProp} onSkip={skip} joint={others.length > 0} />}
      <EcHint hint={loc.hint} mode={mode} />
      <EcAlts
        alts={loc.alts}
        onPick={(m) => {
          search.resetSearch();
          loc.selectCodes(m, loc.H);
        }}
      />
      <EcPeriodRow
        from={search.from}
        setFrom={search.setFrom}
        to={search.to}
        setTo={search.setTo}
        sv={search.sv}
        setSv={search.setSv}
        sd={search.sd}
        setSd={search.setSd}
        sdRef={search.sdRef}
        includeParents={search.includeParents}
        setIncludeParents={search.setIncludeParents}
      />
      <button
        type="button"
        className="dbtn"
        id="eGo"
        disabled={search.goDisabled}
        onClick={() => search.startSearch(loc.chosen)}
      >
        {search.goLabel}
      </button>
      <CaptchaBox cap={search.cap} setCap={search.setCap} inputRef={search.capRef} onSubmit={search.submitCaptcha} />
      <DocStatus status={st} />
      <EcResult result={search.result} setFrom={search.setFrom} withoutParents={search.withoutParents} st={st} goUpload={goUpload} />
    </Modal>
  );
}
