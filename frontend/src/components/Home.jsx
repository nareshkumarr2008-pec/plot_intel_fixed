// Home page: left-sidebar tool workspace (EC selected first) with "Check a plot before you buy it." overview below.
import { useEffect } from "react";
import { DS } from "../lib/dataSource.js";
import { fmtIN } from "../lib/format.js";
import { useStore } from "../store/useStore.js";
import HomeWorkspace from "./HomeWorkspace.jsx";

const CHECKS = [
  { label: "Patta & FMB", tool: "tngis" },
  { label: "Encumbrance (EC)", tool: "ec" },
  { label: "Guideline value", tool: "guideline" },
  { label: "Flood & water bodies", tool: "flood" },
  { label: "Soil", tool: "soil" },
  { label: "Plot facing", tool: "shape" },
];

function Coverage() {
  const meta = useStore((s) => s.meta);
  useEffect(() => {
    if (useStore.getState().meta) return undefined;
    let on = true;
    DS.meta()
      .then((m) => on && !useStore.getState().meta && useStore.getState().setMeta(m))
      .catch(() => {}); // the map page reports a server that is down
    return () => {
      on = false;
    };
  }, []);
  if (!meta) return null;
  const n = meta.districts?.length || 0;
  return (
    <p className="home-cover" id="homeCover">
      {fmtIN(meta.parcels)} survey plots · {fmtIN(meta.villages)} villages
      {n ? ` · ${n} district${n > 1 ? "s" : ""}` : ""}
    </p>
  );
}

/** survey plots, one picked out: a drawing, not data */
function PlotsArt() {
  return (
    <svg className="home-art" viewBox="0 0 360 300" aria-hidden="true">
      <g className="home-art-plots">
        <path d="M20 40 L120 22 L132 110 L30 128 Z" />
        <path d="M120 22 L232 30 L224 104 L132 110 Z" />
        <path d="M232 30 L338 48 L330 140 L224 104 Z" />
        <path d="M30 128 L132 110 L140 196 L24 214 Z" />
        <path d="M224 104 L330 140 L322 232 L232 206 Z" />
        <path d="M24 214 L140 196 L150 282 L18 280 Z" />
        <path d="M140 196 L232 206 L240 282 L150 282 Z" />
        <path d="M232 206 L322 232 L340 286 L240 282 Z" />
      </g>
      <path className="home-art-pick" d="M132 110 L224 104 L232 206 L140 196 Z" />
      <circle className="home-art-pin" cx="184" cy="154" r="6" />
    </svg>
  );
}

export default function Home() {
  return (
    <main className="home" id="home">
      <HomeWorkspace>
        {(selectTool) => (
          <>
            <section className="home-hero home-hero-below" aria-labelledby="homeTitle">
              <div className="home-copy">
                <p className="eyebrow">Tamil Nadu · land check by survey number</p>
                <h1 id="homeTitle">
                  Check a plot <em>before</em> you buy it.
                </h1>
                <p className="home-lead">
                  Find a survey number on the map and get one land report from the government records and maps:
                  ownership, loans, guideline value, flood risk and more.
                </p>
                <ul className="home-checks" aria-label="What the land report covers">
                  {CHECKS.map((c) => (
                    <li key={c.label}>
                      <button
                        type="button"
                        className="home-check-btn"
                        data-check-tool={c.tool}
                        onClick={() => selectTool(c.tool)}
                      >
                        {c.label}
                      </button>
                    </li>
                  ))}
                </ul>
                <Coverage />
              </div>
              <PlotsArt />
            </section>
            <p className="home-foot">A guide to the public records, not legal advice. Confirm with the original documents.</p>
          </>
        )}
      </HomeWorkspace>
    </main>
  );
}
