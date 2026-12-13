// First-page tools workspace: PlotChoice brand in top-left header, active tool title + "Start on the map"
// in top-right header, left sidebar tool list (EC selected first), expandable step guide & glossary, and
// inline tool stage with manual selection + Village/Survey/Map parcel picking.
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { DS } from "../lib/dataSource.js";
import { openMapPage } from "../lib/route.js";
import { useStore } from "../store/useStore.js";
import { InlineModalContext } from "../docs/Modal.jsx";
import { openReport } from "../report/openReport.js";
import { HOME_TOOLS, TOOL_GUIDE } from "./homeToolsData.js";
import HomeManualForm from "./HomeManualForm.jsx";
import {
  burialCheck,
  quarryCheck,
  rwCheck,
  waterCheck,
  gwCheck,
  soilCheck,
  shapeCheck,
  powerCheck,
  nearbyCheck,
  tasmacCheck,
  floodCheck,
  railwayCheck,
  aerodromeCheck,
  defenceCheck,
} from "../panel/checks.jsx";

const EcDialog = lazy(() => import("../docs/EcDialog.jsx"));
const EservicesDialog = lazy(() => import("../docs/EservicesDialog.jsx"));
const TngisDialog = lazy(() => import("../docs/TngisDialog.jsx"));
const TslrDialog = lazy(() => import("../docs/TslrDialog.jsx"));
const GuidelineDialog = lazy(() => import("../docs/GuidelineDialog.jsx"));
const WaqfDialog = lazy(() => import("../docs/WaqfDialog.jsx"));
const EcourtsDialog = lazy(() => import("../docs/EcourtsDialog.jsx"));
const ReraCmdaDialog = lazy(() => import("../docs/ReraCmdaDialog.jsx"));
const TransitDialog = lazy(() => import("../docs/TransitDialog.jsx"));
const UploadDialog = lazy(() => import("../docs/UploadDialog.jsx"));
const ToolsDialog = lazy(() => import("../docs/ToolsDialog.jsx"));

const GROUPS = [...new Set(HOME_TOOLS.map((t) => t.group))];

function ToolGuideBox({ toolId }) {
  const [open, setOpen] = useState(false);
  const g = TOOL_GUIDE[toolId];
  useEffect(() => setOpen(false), [toolId]);
  if (!g) return null;
  return (
    <section className="home-guide" aria-label="Tool overview and steps">
      <div className="home-guide-head">
        <h3>{g.question}</h3>
        <p>{g.lead}</p>
        <div className="home-guide-bar">
          {(g.steps?.length > 0 || g.glossary?.length > 0) && (
            <button type="button" className="home-guide-toggle" onClick={() => setOpen((x) => !x)} aria-expanded={open}>
              {open ? "Hide steps & details ▴" : "Full guide & 4 steps ▾"}
            </button>
          )}
          {g.sourceTag && <span className="home-guide-meta">{g.sourceTag}</span>}
        </div>
      </div>
      {open && (
        <div className="home-guide-body">
          {g.steps?.length > 0 && (
            <ol className="home-guide-steps">
              {g.steps.map((step, i) => (
                <li key={i}>
                  <span className="home-step-num" aria-hidden="true">{i + 1}</span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          )}
          {g.glossary?.length > 0 && (
            <dl className="home-guide-glossary">
              {g.glossary.map(([term, def]) => (
                <div key={term} className="home-guide-term">
                  <dt>{term}</dt>
                  <dd>{def}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
      {g.note && (
        <div className="home-guide-note">
          <b>Note:</b> {g.note}
        </div>
      )}
    </section>
  );
}

function SiteChecksView({ parcel, only }) {
  const keys =
    only === "burial"
      ? [["burial", burialCheck(parcel.burial)]]
      : only === "quarry"
        ? [["quarry", quarryCheck(parcel.quarry)]]
        : [
            ["shape", shapeCheck(parcel.shape)],
            ["rw", rwCheck(parcel.road_widening)],
            ["water", waterCheck(parcel.water)],
            ["gw", gwCheck(parcel.groundwater)],
            ["soil", soilCheck(parcel.soil)],
            ["power", powerCheck(parcel.power)],
            ["flood", floodCheck(parcel.flood)],
            ["tasmac", tasmacCheck(parcel.tasmac)],
            ["railway", railwayCheck(parcel.railway)],
            ["aerodrome", aerodromeCheck(parcel.aerodrome)],
            ["quarry", quarryCheck(parcel.quarry)],
            ["burial", burialCheck(parcel.burial)],
            ["defence", defenceCheck(parcel.defence)],
            ["nearby", nearbyCheck(parcel.nearby)],
          ];
  const visible = keys.filter(([, box]) => !!box);
  if (!visible.length) {
    return <div className="dnote">No site-check data is available for this plot. Search a Village + Survey above to load map layers.</div>;
  }
  return (
    <div className="home-site-checks">
      {visible.map(([k, box]) => (
        <div key={k} className={`${box.cls} ${box.tone}`}>
          {box.body}
        </div>
      ))}
    </div>
  );
}

function QuickParcelFinder({ tool }) {
  const parcel = useStore((s) => s.parcel);
  const [text, setText] = useState("");
  const [survey, setSurvey] = useState("");
  const [list, setList] = useState(null);
  const [sel, setSel] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const timer = useRef(null);
  const seq = useRef(0);

  useEffect(() => () => clearTimeout(timer.current), []);

  const onVillageInput = (e) => {
    const v = e.target.value;
    setText(v);
    setSel(null);
    setErr("");
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const q = v.trim();
      const id = ++seq.current;
      if (q.length < 2) return setList(null);
      try {
        const res = await DS.searchVillages(q);
        if (id === seq.current) setList(res);
      } catch {
        if (id === seq.current) setList(null);
      }
    }, 200);
  };

  const onFind = async (ev) => {
    ev.preventDefault();
    setErr("");
    if (!sel) return setErr("Type at least 2 letters and pick a village from the list.");
    if (!survey.trim()) {
      if (tool.villageCoordFallback && sel.lat != null && sel.lng != null) {
        useStore.getState().selectParcel(
          {
            id: `village-${sel.code}`,
            district: sel.district,
            taluk: sel.taluk,
            village: sel.name,
            survey_no: "-",
            subdiv: "",
            centroid: [+sel.lat, +sel.lng],
          },
          +sel.lng,
          +sel.lat,
        );
        return;
      }
      return setErr("Enter a survey number.");
    }
    setBusy(true);
    try {
      const hit = await DS.findParcel(sel.code, survey.trim());
      if (!hit) {
        setErr(`Survey ${survey.trim()} was not found in ${sel.name}.`);
      } else {
        const [lat, lng] = hit.centroid || [+sel.lat, +sel.lng];
        useStore.getState().selectParcel(hit, lng, lat);
      }
    } catch (e) {
      setErr(e.message || "Could not look up that plot.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="home-finder">
      <div className="home-finder-top">
        <b>Enter Details</b>
      </div>
      <form className="home-finder-row" onSubmit={onFind} autoComplete="off">
        <div className="home-finder-vwrap">
          <input
            aria-label="Search village"
            placeholder="Find plot by village (e.g. Esanai, Padi, Pollachi)"
            value={text}
            onChange={onVillageInput}
          />
          {list && (
            <div className="home-finder-vlist">
              {list.length ? (
                list.map((v) => (
                  <button
                    type="button"
                    key={v.code}
                    onClick={() => {
                      setSel(v);
                      setText(v.name);
                      setList(null);
                    }}
                  >
                    {v.name} <small>· {v.taluk}{v.district ? `, ${v.district}` : ""}</small>
                  </button>
                ))
              ) : (
                <div className="home-finder-empty">No village found</div>
              )}
            </div>
          )}
        </div>
        <input
          aria-label="Search survey number"
          placeholder={tool.villageCoordFallback ? "Survey no. (optional)" : "Survey no."}
          style={{ width: 150 }}
          value={survey}
          onChange={(e) => setSurvey(e.target.value)}
        />
        <button type="submit" className="dbtn" style={{ marginTop: 0, minHeight: 44, padding: "10px 18px" }} disabled={busy}>
          {busy ? "Finding…" : "Load plot"}
        </button>
      </form>
      {err && <div className="derr" style={{ fontSize: 12, marginTop: 6 }}>{err}</div>}
      {parcel && (
        <div className="home-parcel-chip">
          <span>
            Active plot: <b>{parcel.village}</b>, {parcel.taluk} taluk, {parcel.district}
            {parcel.survey_no && parcel.survey_no !== "-"
              ? ` · Survey ${parcel.survey_no}${parcel.subdiv ? "/" + parcel.subdiv : ""}`
              : ""}
          </span>
          <span className="home-parcel-actions">
            <button type="button" className="linkbtn" onClick={() => openReport()}>
              Land report
            </button>
            <button type="button" className="linkbtn" onClick={openMapPage}>
              View on map
            </button>
            <button type="button" className="linkbtn" onClick={() => useStore.getState().clearParcel()}>
              Clear
            </button>
          </span>
        </div>
      )}
    </div>
  );
}

function ActiveToolView({ tool, parcel }) {
  if (tool.needsParcel && !parcel) {
    if (tool.manualLocation) {
      return <HomeManualForm tool={tool} />;
    }
    return (
      <div className="home-need-parcel">
        <div className="dnote">
          Search a <b>Village{tool.villageCoordFallback ? "" : " and Survey number"}</b> above or pick any plot on the
          map to run <b>{tool.label}</b>.
        </div>
        <div className="drow">
          <button type="button" className="dbtn" onClick={openMapPage}>
            Pick plot on the map →
          </button>
        </div>
      </div>
    );
  }
  const key = `${tool.id}:${parcel?.id ?? "none"}`;
  switch (tool.id) {
    case "ec":
      return <EcDialog key={key} />;
    case "patta":
      return <EservicesDialog key={key} kind="patta" />;
    case "fmb":
      return <EservicesDialog key={key} kind="fmb" />;
    case "areg":
      return <EservicesDialog key={key} kind="areg" />;
    case "tngis":
      return <TngisDialog key={key} />;
    case "tslr":
      return <TslrDialog key={key} />;
    case "guideline":
      return <GuidelineDialog key={key} />;
    case "upload":
      return <UploadDialog key={key} fromHeader={!parcel} />;
    case "ecourts":
      return <EcourtsDialog key={key} />;
    case "waqf":
      return <WaqfDialog key={key} />;
    case "rera":
      return <ReraCmdaDialog key={key} authority="RERA" />;
    case "cmda":
      return <ReraCmdaDialog key={key} authority="CMDA" />;
    case "railway":
      return <TransitDialog key={key} mode="railway" />;
    case "bus":
      return <TransitDialog key={key} mode="bus" />;
    case "burial":
      return <SiteChecksView parcel={parcel} only="burial" />;
    case "quarry":
      return <SiteChecksView parcel={parcel} only="quarry" />;
    case "site":
      return <SiteChecksView parcel={parcel} only="all" />;
    case "calculators":
      return <ToolsDialog key="tools-inline" />;
    default:
      return <EcDialog key={key} />;
  }
}

export default function HomeWorkspace({ children }) {
  const [activeId, setActiveId] = useState("ec");
  const parcel = useStore((s) => s.parcel);
  const topRef = useRef(null);
  const activeTool = HOME_TOOLS.find((t) => t.id === activeId) || HOME_TOOLS[0];
  const selectTool = (id) => {
    setActiveId(id);
    topRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="home-shell" ref={topRef}>
      <div className="home-header">
        <div className="home-brand-cell">
          <span className="home-mark">
            Plot<span>Choice</span>
          </span>
        </div>
        <div className="home-topbar">
          <h2 id="homeActiveToolTitle">{activeTool.headerTitle || activeTool.label}</h2>
          <div className="home-topbar-actions">
            <button type="button" className="home-start" id="homeStart" onClick={openMapPage}>
              Start on the map
              <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 12h14M13 6l6 6-6 6" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div className="home-body">
        <aside className="home-side" aria-label="Property verification tools">
          <nav className="home-side-nav">
            {GROUPS.map((g) => (
              <div key={g} className="home-side-group">
                <div className="home-side-heading">{g}</div>
                {HOME_TOOLS.filter((t) => t.group === g).map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    data-home-tool={t.id}
                    className={`home-side-item${t.id === activeTool.id ? " active" : ""}`}
                    onClick={() => setActiveId(t.id)}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            ))}
          </nav>
        </aside>

        <div className="home-main">
          <div className="home-stage">
            <ToolGuideBox toolId={activeTool.id} />

            <section className="home-card" aria-label={activeTool.label}>
              <QuickParcelFinder tool={activeTool} />
              <InlineModalContext.Provider value={true}>
                <Suspense fallback={<div className="dhint">Loading tool…</div>}>
                  <ActiveToolView tool={activeTool} parcel={parcel} />
                </Suspense>
              </InlineModalContext.Provider>
            </section>

            {typeof children === "function" ? children(selectTool) : children}
          </div>
        </div>
      </div>
    </div>
  );
}
