// First-page tools workspace: PlotChoice brand in top-left header, active tool title + "Start on the map"
// in top-right header, left sidebar tool list (EC selected first), expandable step guide & glossary, and
// inline tool stage with manual selection + Village/Survey/Map parcel picking.
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { DS } from "../lib/dataSource.js";
import { openMapPage } from "../lib/route.js";
import { WEBSITE_URL } from "../lib/site.js";
import { useStore } from "../store/useStore.js";
import { useCloseOutside } from "../lib/useVillageSearch.js";
import { InlineModalContext } from "../docs/Modal.jsx";
import { tngisOnLoad } from "../docs/tngisLogic.js";
import { openReport } from "../report/openReport.js";
import { HOME_TOOLS, TOOL_GUIDE } from "./homeToolsData.js";
import HomeManualForm from "./HomeManualForm.jsx";
import ProductSwitch from "./ProductSwitch.jsx";
import TngisAccountButtons from "./TngisAccountButtons.jsx";
import {
  burialCheck,
  quarryCheck,
  rwCheck,
  waterCheck,
  gwCheck,
  borewellCheck,
  soilCheck,
  shapeCheck,
  powerCheck,
  nearbyCheck,
  tasmacCheck,
  aerodromeCheck,
  floodCheck,
  defenceCheck,
} from "../panel/checks.jsx";

const EcDialog = lazy(() => import("../docs/EcDialog.jsx"));
const TngisDialog = lazy(() => import("../docs/TngisDialog.jsx"));
const TslrDialog = lazy(() => import("../docs/TslrDialog.jsx"));
const GuidelineDialog = lazy(() => import("../docs/GuidelineDialog.jsx"));
const WaqfDialog = lazy(() => import("../docs/WaqfDialog.jsx"));
const EcourtsDialog = lazy(() => import("../docs/EcourtsDialog.jsx"));
const ReraCmdaDialog = lazy(() => import("../docs/ReraCmdaDialog.jsx"));
const TransitDialog = lazy(() => import("../docs/TransitDialog.jsx"));
const UploadDialog = lazy(() => import("../docs/UploadDialog.jsx"));
const ToolsDialog = lazy(() => import("../docs/ToolsDialog.jsx"));

const CALCULATOR_TOOLS = [
  { id: "stamp", group: "Calculators", label: "Stamp duty & registration fee", headerTitle: "Stamp duty & registration fee", needsParcel: false },
  { id: "gains", group: "Calculators", label: "Capital gains", headerTitle: "Capital gains", needsParcel: false },
  { id: "flat", group: "Calculators", label: "Flat (apartment) value", headerTitle: "Flat (apartment) value", needsParcel: false },
  { id: "building", group: "Calculators", label: "Building value", headerTitle: "Building value", needsParcel: false },
  { id: "area", group: "Converters", label: "Area units", headerTitle: "Area units", needsParcel: false },
  { id: "length", group: "Converters", label: "Length units", headerTitle: "Length units", needsParcel: false },
  { id: "price", group: "Converters", label: "Land price", headerTitle: "Land price", needsParcel: false },
  { id: "sro", group: "Lookups", label: "Find your SRO", headerTitle: "Find your SRO", needsParcel: false },
  { id: "owner", group: "Lookups", label: "Find property owner", headerTitle: "Find property owner", needsParcel: false },
  { id: "glossary", group: "Reference", label: "Land words glossary", headerTitle: "Land words glossary", needsParcel: false },
];

const ALL_SIDEBAR_TOOLS = [...HOME_TOOLS, ...CALCULATOR_TOOLS];
const GROUPS = [...new Set(ALL_SIDEBAR_TOOLS.map((t) => t.group))];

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

const SITE_CHECKS = {
  soil: (p) => ["soil", soilCheck(p.soil)],
  road_widening: (p) => ["rw", rwCheck(p.road_widening)],
  water: (p) => ["water", waterCheck(p.water)],
  power: (p) => ["power", powerCheck(p.power)],
  groundwater: (p) => ["gw", gwCheck(p.groundwater)],
  borewell: (p) => ["borewell", borewellCheck(p.groundwater)],
  shape: (p) => ["shape", shapeCheck(p.shape)],
  burial: (p) => ["burial", burialCheck(p.burial)],
  quarry: (p) => ["quarry", quarryCheck(p.quarry)],
  aerodrome: (p) => ["aerodrome", aerodromeCheck(p.aerodrome)],
  flood: (p) => ["flood", floodCheck(p.flood)],
  defence: (p) => ["defence", defenceCheck(p.defence)],
  tasmac: (p) => ["tasmac", tasmacCheck(p.tasmac)],
  nearby: (p) => ["nearby", nearbyCheck(p.nearby)],
};

function SiteChecksView({ parcel, tool }) {
  const getter = SITE_CHECKS[tool.id];
  const entry = getter ? getter(parcel) : null;
  const box = entry?.[1] || null;
  if (!box) {
    return (
      <div className={parcel.centroid ? "rw small good" : "dnote"}>
        {parcel.centroid
          ? `Clear — no issue or overlap was detected on mapped ${tool.label} layers for this plot.`
          : `No spatial coordinates for this manual entry. Search a Village + Survey number above or pick a plot on the map to run ${tool.label}.`}
      </div>
    );
  }
  return (
    <div className="home-site-checks">
      <div key={entry[0]} className={`${box.cls} ${box.tone}`}>
        {box.body}
      </div>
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
  const formRef = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);
  useCloseOutside(formRef, !!list, () => setList(null));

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
    const picked = sel || (list?.length === 1 ? list[0] : null);
    if (!picked) return setErr("Type at least 2 letters and pick a village from the list.");
    if (!sel) {
      setSel(picked);
      setText(picked.name);
      setList(null);
    }
    const sv = survey.trim();
    if (picked.n === 0 || picked.source) {
      if (!sv && !tool.villageCoordFallback) return setErr("Enter a survey number.");
      const [rawSv, rawSub = ""] = sv.split("/");
      useStore.getState().selectParcel(
        {
          id: `place-${picked.code}-${sv || "loc"}`,
          district: picked.district || "",
          taluk: picked.taluk || "",
          village: picked.name,
          survey_no: rawSv.trim() || "-",
          subdiv: rawSub.trim(),
          centroid: [+picked.lat, +picked.lng],
          rev_codes: {},
          directoryOnly: true,
        },
        +picked.lng,
        +picked.lat,
      );
      return;
    }
    if (!sv) {
      if (tool.villageCoordFallback && picked.lat != null && picked.lng != null) {
        useStore.getState().selectParcel(
          {
            id: `village-${picked.code}`,
            district: picked.district,
            taluk: picked.taluk,
            village: picked.name,
            survey_no: "-",
            subdiv: "",
            centroid: [+picked.lat, +picked.lng],
          },
          +picked.lng,
          +picked.lat,
        );
        return;
      }
      return setErr("Enter a survey number.");
    }
    setBusy(true);
    try {
      const hit = await DS.findParcel(picked.code, sv);
      if (!hit) {
        setErr(`Survey ${sv} was not found in ${picked.name}.`);
      } else {
        const [lat, lng] = hit.centroid || [+picked.lat, +picked.lng];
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
      <form
        ref={formRef}
        className="home-finder-row"
        onSubmit={onFind}
        onKeyDown={(e) => e.key === "Escape" && setList(null)}
        autoComplete="off"
      >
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
                    key={`${v.code}-${v.district || ""}-${v.taluk || ""}`}
                    onClick={() => {
                      setSel(v);
                      setText(v.name);
                      setList(null);
                    }}
                  >
                    {v.name}{" "}
                    <small>
                      · {v.taluk}
                      {v.district ? `, ${v.district}` : ""}
                      {v.n === 0 ? " · Urban / directory" : ""}
                    </small>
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
        <button type="submit" className="dbtn" disabled={busy}>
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
      return <TngisDialog key={key} recordKind="patta" />;
    case "fmb":
      return <TngisDialog key={key} recordKind="fmb" />;
    case "areg":
      return <TngisDialog key={key} recordKind="areg" />;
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
    case "stamp":
    case "gains":
    case "flat":
    case "building":
    case "area":
    case "length":
    case "price":
    case "sro":
    case "owner":
    case "glossary":
      return <ToolsDialog key={`tools-${tool.id}`} tool={tool.id} />;
    default:
      if (SITE_CHECKS[tool.id]) return <SiteChecksView parcel={parcel} tool={tool} />;
      return <EcDialog key={key} />;
  }
}

// the short list under the home page's search: one link per record, each opening its tool here
export const RECORD_LINKS = [
  { group: "Records", ids: ["ec", "patta", "tngis", "fmb", "areg", "tslr", "guideline", "upload"] },
  { group: "Courts and approvals", ids: ["ecourts", "waqf", "rera", "cmda"] },
];

function RecordLinks({ onPick }) {
  return (
    <div className="record-links">
      {RECORD_LINKS.map((g) => (
        <section key={g.group} aria-label={g.group}>
          <h3>{g.group}</h3>
          <ul>
            {g.ids.map((id) => {
              const t = HOME_TOOLS.find((x) => x.id === id);
              return (
                <li key={id}>
                  <button type="button" className="record-link" data-record-link={id} onClick={() => onPick(id)}>
                    {t.label}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}

// With an intro (the home page's search hero), the header keeps only the brand and the product switch; below the
// intro, under `title`, comes a short list of records, and the tool workspace opens only once one is picked.
export default function HomeWorkspace({ children, intro = null, title = "" }) {
  const [activeId, setActiveId] = useState("ec");
  const parcel = useStore((s) => s.parcel);
  const topRef = useRef(null);
  const toolsRef = useRef(null);
  useEffect(() => {
    if (useStore.getState().tngis.configured) return;
    tngisOnLoad({ api, setTngis: useStore.getState().setTngis });
  }, []);
  const activeTool = ALL_SIDEBAR_TOOLS.find((t) => t.id === activeId) || ALL_SIDEBAR_TOOLS[0];
  const selectTool = (id) => {
    setActiveId(id);
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  };

  const loginBtn = (
    <TngisAccountButtons
      loginId="homeLogin"
      logoutId="homeLogout"
      loginClassName="home-tools home-login-btn"
      logoutClassName="home-tools home-login-btn"
    />
  );

  const ToolTitle = intro ? "h3" : "h2";
  const topbar = (
    <div className="home-topbar">
      <ToolTitle id="homeActiveToolTitle">{activeTool.headerTitle || activeTool.label}</ToolTitle>
      <div className="home-topbar-actions">
        {!intro && loginBtn}
        <button type="button" className="home-start" id="homeStart" onClick={openMapPage}>
          Start on the map
          <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 12h14M13 6l6 6-6 6" />
          </svg>
        </button>
      </div>
    </div>
  );

  return (
    <div className="home-shell" ref={topRef}>
      <div className={`home-header${intro ? " solo" : ""}`}>
        <div className="home-brand-cell">
          <span className="home-mark">
            Plot<span>Choice</span>
          </span>
          {WEBSITE_URL && (
            <a className="home-site" id="homeSite" href={WEBSITE_URL}>
              <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M19 12H5M11 6l-6 6 6 6" />
              </svg>
              Back to PlotChoice
            </a>
          )}
          <ProductSwitch />
        </div>
        {intro ? <div className="home-header-actions">{loginBtn}</div> : topbar}
      </div>

      {intro && title && (
        <h2 className="home-services-title" id="homeServicesTitle" ref={toolsRef}>
          {title}
        </h2>
      )}
      <div className="home-body">
          <aside className="home-side" aria-label="Property verification tools">
            <nav className="home-side-nav">
              {GROUPS.map((g) => (
                <div key={g} className="home-side-group">
                  <div className="home-side-heading">{g}</div>
                  {ALL_SIDEBAR_TOOLS.filter((t) => t.group === g).map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      data-home-tool={t.id}
                      className={`home-side-item${t.id === activeTool.id ? " active" : ""}`}
                      onClick={() => selectTool(t.id)}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
              ))}
            </nav>
          </aside>

          <div className="home-main">
            {intro && topbar}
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
      {intro}
    </div>
  );
}
