// Home page: what PlotChoice does, with the two ways in: Start (the map) and Tools (calculators and lookups).
import { useEffect } from "react";
import { DS } from "../lib/dataSource.js";
import { fmtIN } from "../lib/format.js";
import { openMapPage } from "../lib/route.js";
import { WEBSITE_URL } from "../lib/site.js";
import { useStore } from "../store/useStore.js";

const CHECKS = ["Patta & FMB", "Encumbrance (EC)", "Guideline value", "Flood & water bodies", "Soil", "Plot facing"];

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
      <div className="home-bar">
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
      </div>
      <section className="home-hero" aria-labelledby="homeTitle">
        <div className="home-copy">
          <p className="eyebrow">Tamil Nadu · land check by survey number</p>
          <h1 id="homeTitle">
            Check a plot <em>before</em> you buy it.
          </h1>
          <p className="home-lead">
            Find a survey number on the map and get one land report from the government records and maps: ownership,
            loans, guideline value, flood risk and more.
          </p>
          <ul className="home-checks" aria-label="What the land report covers">
            {CHECKS.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <div className="home-actions">
            <button type="button" className="home-start" id="homeStart" onClick={openMapPage}>
              Start on the map
              <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 12h14M13 6l6 6-6 6" />
              </svg>
            </button>
            <button
              type="button"
              className="home-tools"
              id="homeTools"
              onClick={() => useStore.getState().openDialog("tools", {})}
            >
              <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M4 7h16M4 12h16M4 17h10" />
              </svg>
              Tools
            </button>
          </div>
          <p className="home-tools-note">Tools: stamp duty, capital gains, flat value, unit converters, SRO and owner lookup.</p>
          <Coverage />
        </div>
        <PlotsArt />
      </section>
      <p className="home-foot">A guide to the public records, not legal advice. Confirm with the original documents.</p>
    </main>
  );
}
