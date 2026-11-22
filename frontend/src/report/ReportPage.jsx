// The land report document (was the HTML template inside LandReport.open() in legacy/report.js).
// Rendered inside the preview iframe by LandReport.jsx; the legacy class names / ids are kept so report.css applies.
// The sections live in ./page/ (one component per file); this file only composes them.
import { score, ruleText, checklists, reportId } from "./logic.js";
import { initialTheme } from "./page/initialTheme.js";
import { reportTitle } from "./page/reportTitle.js";
import { Toc } from "./page/Toc.jsx";
import { useTheme } from "./page/useTheme.js";
import { reportText } from "./page/reportText.js";
import { ReportBar } from "./page/ReportBar.jsx";
import { Hero } from "./page/Hero.jsx";
import { ScoreBars } from "./page/ScoreBars.jsx";
import { Verdict } from "./page/Verdict.jsx";
import { LandAnalysis } from "./page/LandAnalysis.jsx";
import { Checklists } from "./page/Checklists.jsx";
import { NextSteps } from "./page/NextSteps.jsx";
import { ScoreRules } from "./page/ScoreRules.jsx";
import { ScoreNotes } from "./page/ScoreNotes.jsx";
import { Disclaimer } from "./page/Disclaimer.jsx";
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
import { FmbCard } from "./page/cards/FmbCard.jsx";

export { initialTheme, reportTitle, Toc };

/**
 * props: parcel, facts, now (Date, fixed per open), ai (null while the summary is being written,
 *        {j} when it arrived, {error} when it failed), onPrint (print button; hidden in the modal)
 */
export default function ReportPage({ parcel: p, facts, now, ai = null, onPrint }) {
  const f = facts || {};
  const [theme, toggleTheme] = useTheme();
  const onMap = !!p.geometry;
  const sc = score(p, f);
  const { clear, open } = checklists(p, f);
  const txt = reportText(ruleText(p, f, sc), ai, sc.level);

  return (
    <div id="landReport" data-theme={theme}>
      <ReportBar
        aiCls={txt.aiCls}
        aiText={txt.aiText}
        aiTitle={txt.aiTitle}
        theme={theme}
        onToggleTheme={toggleTheme}
        onPrint={onPrint}
      />
      <div className="paper">
        <Hero p={p} onMap={onMap} now={now} rid={reportId(p, now)} sc={sc} />
        <ScoreBars cats={sc.cats} />
        <ScoreNotes sc={sc} />
        <Verdict level={sc.level} headline={txt.headline} summary={txt.summary} />
        <LandAnalysis level={sc.level} clearCount={clear.length} openCount={open.length} toConfirm={txt.toConfirm} />
        <Checklists clear={clear} open={open} />
        <PropertyCard p={p} f={f} onMap={onMap} />
        <EcCard p={p} f={f} />
        <RoadCard p={p} />
        <OwnershipCard f={f} />
        <PattaCard p={p} f={f} />
        <AregCard f={f} />
        <WaterCard p={p} />
        <GvCard p={p} f={f} />
        <WaqfCard f={f} />
        <PowerCard p={p} />
        <BurialCard p={p} />
        <FacilitiesCard p={p} f={f} />
        <NearbyCard p={p} />
        <NuisanceCard p={p} />
        <TasmacCard p={p} />
        <GwCard p={p} />
        <FmbCard f={f} />
        <NextSteps steps={txt.nextSteps} />
        <ScoreRules />
        <Disclaimer by={txt.by} />
      </div>
    </div>
  );
}
