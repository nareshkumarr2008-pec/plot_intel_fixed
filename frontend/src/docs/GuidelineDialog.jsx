// Guideline value from TNREGINET (no captcha), used when the TNGIS GI Viewer gives none. Props: forReport.
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { fmtWhen } from "../lib/format.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, ReportButton, RunBanner, checkFetcher, subFor } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { useLifetime } from "./useLifetime.js";
import { GuidelineResult } from "./resultViews.jsx";

const guidelineBody = (p, form, E = {}, pin = null) => ({
  survey_no: form.surveyNo.trim() || p.survey_no,
  sub_division: form.subDiv.trim(),
  district: form.district.trim() || p.district,
  taluk: form.taluk.trim() || p.taluk || "",
  village: form.village.trim() || p.village,
  reg_district: E.reg_district || "",
  sro: form.sro.trim() || E.sro || "",
  reg_village: E.reg_village || "",
  lat: pin?.lat ?? null,
  lng: pin?.lng ?? null,
});

export default function GuidelineDialog({ forReport = false }) {
  const [p] = useState(() => useStore.getState().parcel);
  const [label] = useState(() => stepLabel(useStore.getState().chain));
  const st = useDocStatus();
  const [form, setForm] = useState(() => {
    const ec = p ? useStore.getState().getFacts(p).ec || {} : {};
    return {
      district: p?.district || "",
      taluk: p?.taluk || "",
      village: p?.village || "",
      surveyNo: p?.survey_no == null ? "" : String(p.survey_no),
      subDiv: p ? subFor(p) : "",
      sro: ec.sro || "",
    };
  });
  const [result, setResult] = useState(null);
  const { mounted, later } = useLifetime();
  const started = useRef(false);

  const setField = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const lookup = async () => {
    if (!p) return;
    if (!(form.surveyNo.trim() || p.survey_no)) return st.err("Enter a survey number.");
    st.busy("Reading the guideline value from TNREGINET (Registration Department). This takes about 30 seconds.");
    try {
      await checkFetcher();
      const s = useStore.getState();
      const r = await api("/api/docs/guideline/lookup", guidelineBody(p, form, s.getFacts(p).ec, s.pin));
      useStore.getState().setFact(p, "guideline", { when: new Date().toISOString(), ...r });
      if (!mounted.current) return;
      setResult(r);
      if (r.status === "success") st.ok(`Guideline value from tnreginet.gov.in · ${fmtWhen()}`);
      else st.err(r.message || "No guideline value is listed for this survey.");
    } catch (e) {
      if (mounted.current) st.err(e.message);
    }
    if (mounted.current && forReport && useStore.getState().chain) later(advance, 1500);
  };

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (!p) {
      useStore.getState().closeDialog();
      return;
    }
    if (forReport) {
      lookup();
    } else {
      checkFetcher()
        .then(() => {
          if (mounted.current) st.ok("Plot details loaded. Review survey, village or SRO and click Get guideline value.");
        })
        .catch((e) => {
          if (mounted.current) st.err(e.message);
        });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p) return null;

  return (
    <Modal title="Guideline value" busy={st.isBusy}>
      <ParcelLine p={p} />
      {forReport && (
        <RunBanner label={`${label} · Guideline value`} onSkip={advance}>
          From TNREGINET, no captcha.
        </RunBanner>
      )}
      <div className="dgrid3">
        <label>
          District
          <input id="glDist" value={form.district} onChange={(e) => setField("district", e.target.value)} />
        </label>
        <label>
          Taluk
          <input id="glTaluk" value={form.taluk} onChange={(e) => setField("taluk", e.target.value)} />
        </label>
        <label>
          Village
          <input id="glVillage" value={form.village} onChange={(e) => setField("village", e.target.value)} />
        </label>
      </div>
      <div className="dgrid3">
        <label>
          Survey number
          <input id="glSv" value={form.surveyNo} onChange={(e) => setField("surveyNo", e.target.value)} />
        </label>
        <label>
          Sub-division
          <input id="glSd" placeholder="If any" value={form.subDiv} onChange={(e) => setField("subDiv", e.target.value)} />
        </label>
        <label>
          SRO (optional)
          <input id="glSro" placeholder="Auto-matched if empty" value={form.sro} onChange={(e) => setField("sro", e.target.value)} />
        </label>
      </div>
      <div className="drow">
        <button type="button" className="dbtn" id="glGo" style={{ marginTop: 0 }} onClick={lookup}>
          Get guideline value
        </button>
      </div>
      <DocStatus status={st} />
      <div id="xResult">
        {result && (
          <>
            <GuidelineResult r={result} />
            <div className="ecbtns">
              <ReportButton />
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
