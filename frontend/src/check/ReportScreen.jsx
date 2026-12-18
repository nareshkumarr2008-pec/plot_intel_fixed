// The buyer report: one scrolling page for one survey. The plot, the verdict line, the top results, then the four
// buyer sections with a "one more step" card for each record that would finish a check, "Before you pay", and save
// and share. Every result comes from the existing checks (report/logic), so this page and the full report agree.
// Tabs: Report (this page), Map (the plot on the map), Records (the full detailed report on the map page).
import { useEffect, useMemo, useState } from "react";
import { DS } from "../lib/dataSource.js";
import { useStore, useFacts } from "../store/useStore.js";
import { openHomePage } from "../lib/route.js";
import { mapReady } from "../lib/deepLink.js";
import { showParcel } from "../map/navigation.js";
import { openReport } from "../report/openReport.js";
import { buildModel } from "../report/logic/reportModel.js";
import { surveyLabel, areaUnits } from "../report/logic/plot.js";
import { NOT_CHECKED } from "../report/logic/checkStatus.js";
import { verdictLine, progress } from "../report/logic/verdictLine.js";
import { buyerSections, beforeYouPay, finishingSteps, CHECK_TERM, ALL_RECORD_STEPS } from "../report/logic/buyerSections.js";
import { isUrban, offeredSteps, stepDone, startChain } from "../docs/chain.js";
import { GLOSSARY } from "../tools/glossary.js";
import { fmtIN } from "../lib/format.js";
import CheckSummary from "../components/CheckSummary.jsx";
import ProductSwitch from "../components/ProductSwitch.jsx";
import PlotShape from "./PlotShape.jsx";
import VerdictLine from "./VerdictLine.jsx";
import FindingRow from "./FindingRow.jsx";
import FoldedRows from "./FoldedRows.jsx";
import OneMoreStep from "./OneMoreStep.jsx";
import BeforeYouPay from "./BeforeYouPay.jsx";
import ShareBar from "./ShareBar.jsx";
import { Loading, NotFound, SiteDown, OfflineBar } from "./ReportStates.jsx";
import { SAMPLE_PARCEL, SAMPLE_FACTS } from "./sampleReport.js";

const TERM = new Map(GLOSSARY.map((g) => [g.term, g]));

/** find the survey and make it the selected plot, so the record dialogs work on it */
export function usePlot(village, survey) {
  const [state, setState] = useState({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!village) return undefined;
    let on = true;
    setState({ status: "loading" });
    DS.findParcel(village, survey)
      .then((p) => {
        if (!on) return;
        if (!p) return setState({ status: "notfound" });
        const [lat, lng] = p.centroid || [];
        useStore.getState().selectParcel(p, lng, lat);
        setState({ status: "ready", parcel: p });
      })
      .catch(() => on && setState({ status: "down" }));
    return () => {
      on = false;
    };
  }, [village, survey, attempt]);
  return { ...state, retry: () => setAttempt((a) => a + 1) };
}

/** open the map page with this plot selected, then (records) the full report */
async function toMap(p, records = false) {
  location.hash = "#map";
  await mapReady();
  showParcel(p);
  if (records) openReport({ force: true });
}

function ReportHeader({ parcel, sample }) {
  return (
    <header className="rs-header">
      <a
        href="#"
        className="rs-brand"
        onClick={(e) => {
          e.preventDefault();
          openHomePage();
        }}
      >
        Plot<span>Choice</span>
      </a>
      <ProductSwitch />
      <nav className="rs-tabs" aria-label="Report views">
        <a href="#" aria-current="page" onClick={(e) => e.preventDefault()}>
          Report
        </a>
        <button type="button" onClick={() => toMap(parcel)} disabled={sample}>
          Map
        </button>
        <button type="button" onClick={() => toMap(parcel, true)} disabled={sample}>
          Records
        </button>
      </nav>
    </header>
  );
}

function PlotHead({ p }) {
  const a = areaUnits(p);
  return (
    <div className="rs-plot">
      <PlotShape geometry={p.geometry} />
      <div>
        <h1>
          S.No. {surveyLabel(p)}, {p.village}
        </h1>
        <p>
          {[p.taluk, p.district].filter(Boolean).join(", ")}
          {p.area_sqm ? ` · ${a.acres.toFixed(2)} acres · ${fmtIN(Math.round(a.sqft))} sq ft` : ""}
        </p>
      </div>
    </div>
  );
}

function Body({ p, facts, sample }) {
  const model = useMemo(() => buildModel(p, facts, new Date()), [p, facts]);
  const checks = model.checks;
  const urban = isUrban(p);
  const line = verdictLine(model.sc.verdict, checks);
  const prog = progress(checks);
  const sections = buyerSections(checks, { urban });
  const chips = checks.filter((c) => c.status !== NOT_CHECKED && c.finding).map((c) => ({ id: c.id, status: c.status, label: c.finding }));
  const offered = offeredSteps(p);
  const open = sample ? [] : ALL_RECORD_STEPS.filter((k) => offered.includes(k) && !stepDone(k, facts, p));
  const finishing = finishingSteps(checks, urban).filter((k) => open.includes(k));
  const allSteps = [...finishing, ...open.filter((k) => !finishing.includes(k))];
  const get = (k) => (k === "ecourts" ? useStore.getState().openDialog("ecourts", {}) : startChain([k], { stay: true }));
  const used = new Set();
  const termFor = (c) => {
    const t = TERM.get(CHECK_TERM[c.id]);
    if (!t || used.has(t.term)) return null;
    used.add(t.term);
    return t;
  };
  const title = `Land check, S.No. ${surveyLabel(p)}, ${p.village}`;

  return (
    <>
      <section className="rs-top" aria-label="Summary">
        <PlotHead p={p} />
        <VerdictLine line={line} />
        <CheckSummary items={chips} />
        <p className="rs-progress">
          {prog.text}
          {prog.done < prog.total && !sample ? ". The rest need the records below." : "."}
        </p>
        {allSteps.length > 0 && (
          <div className="rs-all">
            <button type="button" className="rs-btn rs-btn-blue" onClick={() => startChain(allSteps, { stay: true })}>
              Get all records
            </button>
            <p>
              {allSteps.length} {allSteps.length === 1 ? "record" : "records"}, one after another
              {finishing.length > 0 && finishing.length < allSteps.length
                ? `, starting with the ${finishing.length} that finish the check`
                : ""}
              . Some sites ask for a captcha or an OTP.
            </p>
          </div>
        )}
      </section>
      {sections.map((s) => (
        <section key={s.id} className="rs-section" aria-labelledby={`sec-${s.id}`}>
          <h2 id={`sec-${s.id}`}>{s.title}</h2>
          {s.rows.length > 0 && (
            <ul className="findings">
              {s.rows.map((c) => (
                <FindingRow key={c.id} check={c} term={termFor(c)} />
              ))}
            </ul>
          )}
          {s.steps.length > 0 && (
            <ul className="one-more-list">
              {s.steps.map((k) => (
                <OneMoreStep key={k} step={k} onGet={get} disabled={sample} />
              ))}
            </ul>
          )}
          <FoldedRows checks={s.folded} termFor={termFor} />
        </section>
      ))}
      <BeforeYouPay items={beforeYouPay(model.lists, checks)} />
      <ShareBar title={title} line={line.text} sample={sample} />
      <p className="rs-foot">A guide to the public records, not legal advice. Confirm with the original documents.</p>
    </>
  );
}

function LiveReport({ village, survey }) {
  const r = usePlot(village, survey);
  const facts = useFacts(r.parcel);
  if (r.status === "loading") return <Loading />;
  if (r.status === "notfound") return <NotFound survey={survey} />;
  if (r.status === "down") return <SiteDown onRetry={r.retry} />;
  const p = r.parcel;
  return (
    <>
      {p.match === "parent" && (
        <p className="rs-notice" role="status">
          Survey {p.requested || survey} is not drawn on the map yet. This report is for survey {surveyLabel(p)}, the survey it was
          divided from.
        </p>
      )}
      <Body p={p} facts={facts} sample={false} />
    </>
  );
}

export default function ReportScreen({ route }) {
  const sample = route.page === "sample";
  const parcel = useStore((s) => s.parcel);
  return (
    <div className="report-screen">
      <ReportHeader parcel={sample ? SAMPLE_PARCEL : parcel} sample={sample || !parcel} />
      <OfflineBar />
      <main className="rs-main">
        {sample ? (
          <>
            <p className="rs-notice rs-sample" role="status">
              Sample report. The plot, the village and the records are made up.
            </p>
            <Body p={SAMPLE_PARCEL} facts={SAMPLE_FACTS} sample />
          </>
        ) : (
          <LiveReport village={route.village} survey={route.survey} />
        )}
      </main>
    </div>
  );
}
