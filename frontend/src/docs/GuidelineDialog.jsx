// Guideline value from tnreginet (no captcha) - used when the TNGIS G-Value is missing. Props: forReport.
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, ReportButton, checkFetcher, subFor } from "./shared.jsx";
import { advance, stepLabel } from "./chain.js";
import { GuidelineResult } from "./resultViews.jsx";

export default function GuidelineDialog({ forReport = false }) {
  const [p] = useState(() => useStore.getState().parcel);
  const [label] = useState(() => stepLabel(useStore.getState().chain));
  const st = useDocStatus();
  const [result, setResult] = useState(null);
  const alive = useRef(false);
  const timers = useRef([]);
  const started = useRef(false);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      timers.current.forEach(clearTimeout);
      timers.current = [];
    };
  }, []);

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (!p) {
      useStore.getState().closeDialog();
      return;
    }
    (async () => {
      const store = useStore.getState();
      const E = store.getFacts(p).ec || {};
      st.busy("Reading the guideline value from tnreginet (Registration Department)… (about 30 s)");
      try {
        await checkFetcher();
        const r = await api("/api/docs/guideline/lookup", {
          survey_no: p.survey_no,
          sub_division: subFor(p),
          district: p.district,
          village: p.village,
          reg_district: E.reg_district || "",
          sro: E.sro || "",
          reg_village: E.reg_village || "",
        });
        useStore.getState().setFact(p, "guideline", { when: new Date().toISOString(), ...r });
        if (!alive.current) return;
        setResult(r);
        if (r.status === "success") st.ok(`Guideline value from tnreginet · ${new Date().toLocaleString()}`);
        else st.err(r.message || "No guideline value listed for this survey.");
      } catch (e) {
        if (alive.current) st.err(e.message);
      }
      if (!alive.current) return;
      if (forReport && useStore.getState().chain) timers.current.push(setTimeout(() => advance(), 1500));
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p) return null;

  return (
    <Modal title="Guideline value" busy={st.isBusy}>
      <ParcelLine p={p} />
      {forReport && (
        <div className="rprun">
          <b>{label} · Guideline value</b> From tnreginet – no captcha.{" "}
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
