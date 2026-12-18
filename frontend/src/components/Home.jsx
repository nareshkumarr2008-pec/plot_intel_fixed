// Home page: "Check any plot before you pay." with the search card (district, village, survey number), then the
// services one by one (the tool workspace, EC selected first) for people who want a single record.
import { useEffect } from "react";
import { DS } from "../lib/dataSource.js";
import { fmtIN } from "../lib/format.js";
import { openMapPage, SAMPLE_HASH } from "../lib/route.js";
import { useStore } from "../store/useStore.js";
import HomeWorkspace from "./HomeWorkspace.jsx";
import SearchCard from "./SearchCard.jsx";

const CHECKS = [
  { label: "Patta & FMB", tool: "tngis" },
  { label: "Encumbrance (EC)", tool: "ec" },
  { label: "Guideline value", tool: "guideline" },
  { label: "Flood & water bodies", tool: "flood" },
  { label: "Soil", tool: "soil" },
  { label: "Plot facing", tool: "shape" },
];

function useMeta() {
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
  return meta;
}

function Coverage() {
  const meta = useMeta();
  if (!meta) return null;
  const n = meta.districts?.length || 0;
  return (
    <p className="home-cover" id="homeCover">
      {fmtIN(meta.parcels)} survey plots · {fmtIN(meta.villages)} villages
      {n ? ` · ${n} district${n > 1 ? "s" : ""}` : ""}
    </p>
  );
}

function CheckHero() {
  return (
    <section className="check-hero" aria-labelledby="homeTitle">
      <div className="check-hero-copy">
        <h1 id="homeTitle">Check any plot before you pay.</h1>
        <p className="home-lead">
          Type the survey number. We read the government records and maps for you: who owns it, loans and court cases,
          what you can build, and location risks.
        </p>
        <p className="check-free">Free. No login needed.</p>
      </div>
      <div className="check-hero-card">
        <SearchCard />
        <ul className="check-links">
          <li>
            <a
              href="#map"
              id="homeMapLink"
              onClick={(e) => {
                e.preventDefault();
                openMapPage();
              }}
            >
              Find it on the map instead
            </a>
          </li>
          <li>
            <a href={SAMPLE_HASH} id="homeSample">
              See a sample report
            </a>
          </li>
        </ul>
        <Coverage />
      </div>
    </section>
  );
}

export default function Home() {
  return (
    <main className="home" id="home">
      <HomeWorkspace intro={<CheckHero />} title="Or get one record on its own">
        {(selectTool) => (
          <>
            <section className="home-services" aria-labelledby="homeChecksTitle">
              <h3 id="homeChecksTitle">Most asked for</h3>
              <ul className="home-checks" aria-label="Records you can get on their own">
                {CHECKS.map((c) => (
                  <li key={c.label}>
                    <button type="button" className="home-check-btn" data-check-tool={c.tool} onClick={() => selectTool(c.tool)}>
                      {c.label}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
            <p className="home-foot">A guide to the public records, not legal advice. Confirm with the original documents.</p>
          </>
        )}
      </HomeWorkspace>
    </main>
  );
}
