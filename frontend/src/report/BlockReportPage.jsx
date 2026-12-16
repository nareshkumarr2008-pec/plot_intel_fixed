// The land report for several surveys, rendered by ReportPage when the report has a group. One blockModel() call
// feeds every section: the block summary and red flags first, then each survey's records, then the site checks once.
import { useMemo } from "react";
import { blockModel, andList } from "./logic/blockModel.js";
import { reportText } from "./logic/reportText.js";
import { ReportBar } from "./page/ReportBar.jsx";
import { Hero } from "./page/Hero.jsx";
import { QuickSummary } from "./page/QuickSummary.jsx";
import { RedFlags } from "./page/RedFlags.jsx";
import { ScoreBars } from "./page/ScoreBars.jsx";
import { LandAnalysis } from "./page/LandAnalysis.jsx";
import { Coverage } from "./page/Coverage.jsx";
import { NextSteps } from "./page/NextSteps.jsx";
import { ScoreRules } from "./page/ScoreRules.jsx";
import { ScoreNotes } from "./page/ScoreNotes.jsx";
import { Disclaimer } from "./page/Disclaimer.jsx";
import { BlockSummary } from "./page/BlockSummary.jsx";
import { BySurvey } from "./page/BySurvey.jsx";
import { CardFoot } from "./page/CardFoot.jsx";
import { CheckLines } from "./page/CheckLines.jsx";
import { PropertyCard } from "./page/cards/PropertyCard.jsx";
import { EcCard } from "./page/cards/EcCard.jsx";
import { RoadCard } from "./page/cards/RoadCard.jsx";
import { OwnershipCard } from "./page/cards/OwnershipCard.jsx";
import { PattaCard } from "./page/cards/PattaCard.jsx";
import { AregCard } from "./page/cards/AregCard.jsx";
import { WaterCard } from "./page/cards/WaterCard.jsx";
import { GvCard } from "./page/cards/GvCard.jsx";
import { WaqfCard } from "./page/cards/WaqfCard.jsx";
import { PowerCard } from "./page/cards/PowerCard.jsx";
import { BurialCard } from "./page/cards/BurialCard.jsx";
import { FacilitiesCard } from "./page/cards/FacilitiesCard.jsx";
import { NearbyCard } from "./page/cards/NearbyCard.jsx";
import { NuisanceCard } from "./page/cards/NuisanceCard.jsx";
import { TasmacCard } from "./page/cards/TasmacCard.jsx";
import { GwCard } from "./page/cards/GwCard.jsx";
import { SoilCard } from "./page/cards/SoilCard.jsx";
import { ShapeCard } from "./page/cards/ShapeCard.jsx";
import { FmbCard } from "./page/cards/FmbCard.jsx";
import { EcourtsCard } from "./page/cards/EcourtsCard.jsx";
import { LocationCard } from "./page/cards/LocationCard.jsx";
import { Sec } from "./page/SecContext.jsx";

const LOCATION = ["flood_zone", "railway", "aerodrome", "quarry", "defence"];

/** the EC card of a survey: its own EC, the joint EC at its lead survey, or a pointer to that survey */
function SurveyEc({ m, i, share, checks }) {
  const at = (id) => checks.find((c) => c.id === `${id}@${i}`);
  const more = [at("stamp_47a"), at("parent_only")];
  if (!share)
    return <EcCard p={m.p} f={m.f} c={at("encumbrance")} more={more} />;
  if (share.lead !== i)
    return (
      <>
        <div className="ecjoint">
          The EC of S.No. {m.label} was searched together with S.No.{" "}
          {andList(share.labels.filter((l) => l !== m.label))} in one EC; see{" "}
          <a href={`#sv-${share.lead}`}>S.No. {share.labels[0]}</a>.
        </div>
        <CheckLines checks={[at("parent_only")]} />
      </>
    );
  return (
    <>
      <div className="ecjoint">
        One EC covers S.No. {andList(share.labels)}.
      </div>
      <EcCard p={m.p} f={m.f} c={at("encumbrance")} more={more} />
    </>
  );
}

/** one survey's records, under its own heading (each <Sec id> matches an entry of SECTIONS in sections.js) */
function SurveyRecords({ m, i, n, share, checks }) {
  const { p, f } = m;
  const C = m.model.C;
  return (
    <>
      <div className="bhead" id={`sv-${i}`}>
        <div className="eyebrow">
          Survey {i + 1} of {n}
        </div>
        <h2>
          S.No. {m.label}, <em>records</em>
        </h2>
      </div>
      <Sec id="property">
        <PropertyCard p={p} f={f} onMap={!!p.geometry} c={C.boundary} />
      </Sec>
      <Sec id="owner">
        <OwnershipCard f={f} c={C.owner_match} />
      </Sec>
      <Sec id="patta">
        <PattaCard p={p} f={f} c={C.patta} more={[C.wet_land]} />
      </Sec>
      <Sec id="areg">
        <AregCard f={f} C={C} />
      </Sec>
      <Sec id="fmb">
        <FmbCard f={f} c={C.fmb} />
      </Sec>
      <Sec id="ec">
        <SurveyEc m={m} i={i} share={share} checks={checks} />
      </Sec>
      <Sec id="waqf">
        <WaqfCard f={f} c={C.waqf} />
      </Sec>
      <Sec id="ecourts">
        <EcourtsCard f={f} c={C.ecourts} />
      </Sec>
      <Sec id="shape">
        <ShapeCard p={p} />
      </Sec>
      <Sec id="guideline">
        <GvCard p={p} f={f} c={C.guideline} />
      </Sec>
    </>
  );
}

/** a site card, with the result of every survey under it */
function Site({ sec, c, children }) {
  return (
    <Sec id={sec}>
      <CardFoot.Provider value={<BySurvey c={c} />}>
        {children}
      </CardFoot.Provider>
    </Sec>
  );
}

/** props: group ([{parcel, facts}]), now, ai (as for ReportPage), onPrint */
export default function BlockReportPage({ group, now, ai = null, onPrint }) {
  const model = useMemo(() => blockModel(group, now), [group, now]);
  const { members, site: S, checks, sc, lists, rules, fresh, rid } = model;
  const txt = useMemo(
    () => reportText(rules, ai, { verdict: sc.verdict, checks }),
    [rules, ai, sc, checks],
  );
  const from = (id) => members[S[id]?.from ?? 0];
  const p0 = members[0].p;

  return (
    <div id="landReport" className="block">
      <ReportBar onPrint={onPrint} />
      <div className="paper">
        <Hero
          p={p0}
          onMap
          now={now}
          rid={rid}
          sc={sc}
          fresh={fresh}
          block={model}
        />
        <QuickSummary
          v={sc.verdict}
          flags={lists.issues}
          notChecked={lists.notChecked}
          total={checks.length}
          gaps={lists.notCovered.length}
        />
        <BlockSummary model={model} />
        <RedFlags flags={lists.issues} />
        <ScoreBars cats={sc.cats} />
        <ScoreNotes sc={sc} />
        <LandAnalysis
          summary={txt.summary}
          counts={{
            clear: lists.clear.length,
            issues: lists.issues.length,
            notChecked: lists.notChecked.length,
          }}
          toConfirm={txt.toConfirm}
        />
        <Coverage checks={checks} notCovered={lists.notCovered} />
        {members.map((m, i) => (
          <SurveyRecords
            key={m.p.id ?? i}
            m={m}
            i={i}
            n={members.length}
            share={model.shares[i]}
            checks={checks}
          />
        ))}
        <div className="bhead" id="svSite">
          <div className="eyebrow">All {members.length} surveys</div>
          <h2>
            The land and its <em>surroundings</em>
          </h2>
          <p>
            Each check shows the survey with the worst result; the line under it
            gives every survey.
          </p>
        </div>
        <Site sec="road" c={S.road}>
          <RoadCard p={from("road").p} c={S.road} />
        </Site>
        <Site sec="water" c={S.water}>
          <WaterCard p={from("water").p} c={S.water} />
        </Site>
        <Site sec="burial" c={S.burial}>
          <BurialCard p={from("burial").p} c={S.burial} />
        </Site>
        <Site sec="power" c={S.ht_line}>
          <PowerCard p={from("ht_line").p} c={S.ht_line} />
        </Site>
        <Sec id="location">
          <LocationCard
            p={p0}
            C={S}
            P={Object.fromEntries(LOCATION.map((id) => [id, from(id).p]))}
          />
        </Sec>
        <Site sec="nuisance" c={S.nuisance}>
          <NuisanceCard p={from("nuisance").p} c={S.nuisance} />
        </Site>
        <Site sec="tasmac" c={S.tasmac}>
          <TasmacCard p={from("tasmac").p} c={S.tasmac} />
        </Site>
        <Site sec="groundwater" c={S.groundwater}>
          <GwCard p={from("groundwater").p} c={S.groundwater} />
        </Site>
        <Site sec="soil" c={S.soil}>
          <SoilCard p={from("soil").p} c={S.soil} />
        </Site>
        <Site sec="nearby" c={S.nearby}>
          <NearbyCard p={from("nearby").p} c={S.nearby} />
        </Site>
        <Site sec="facilities" c={S.facilities}>
          <FacilitiesCard
            p={from("facilities").p}
            f={from("facilities").f}
            c={S.facilities}
          />
        </Site>
        <NextSteps steps={txt.nextSteps} />
        <ScoreRules />
        <Disclaimer by={txt.by} />
      </div>
    </div>
  );
}
