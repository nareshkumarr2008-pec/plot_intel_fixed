import { fmtIN as fmt } from "../../lib/format.js";
import { ScoreBlock } from "../bodies/ui/ScoreBlock.jsx";
import { dateTime } from "../logic/dates.js";
import { areaUnits, surveyLabel } from "../logic/plot.js";
import { andList } from "../logic/blockModel.js";
import { Freshness } from "./Freshness.jsx";

// Title block: survey heading, intro line, four key facts, when each record was fetched, and the risk score.
// `block`: the multi-survey model, for a report on several surveys.
export function Hero({ p, onMap, now, rid, sc, fresh, block }) {
  const { sqft, acres } = block ? block.area : areaUnits(p);
  const survey = block ? andList(block.members.map((m) => m.label)) : surveyLabel(p);
  const villages = block ? andList([...new Set(block.members.map((m) => m.p.village))]) : p.village;
  return (
    <div className="hero">
      <div className="hl">
        <div className="eyebrow">PlotChoice land report · {p.district || "district not stated"} · Tamil Nadu</div>
        <h1>
          {block ? "Surveys" : "Survey"} {survey}, <em>{villages}.</em>
        </h1>
        <p className="intro">
          {block
            ? `${block.members.length} adjoining surveys reported together: S.No. ${survey}, ${villages} village${p.taluk ? `, ${p.taluk} taluk` : ""}${p.district ? `, ${p.district} district` : ""}. Prepared on ${dateTime(now)} from the public records listed below.`
            : `S.No. ${survey}, ${p.village} village${p.all_surveys && p.all_surveys.includes(",") ? ` (surveys ${p.all_surveys})` : ""}${p.taluk ? `, ${p.taluk} taluk` : ""}${p.district ? `, ${p.district} district` : ""}. Prepared on ${dateTime(now)} from ${onMap ? "the public records listed below" : "the uploaded document only (plot not on the map)"}.`}
        </p>
        <div className="facts">
          <div>
            <span>Area</span>
            {onMap ? (
              <>
                <b>{fmt(sqft)} sq ft</b>
                <i>{acres.toFixed(2)} acre</i>
              </>
            ) : (
              <>
                <b>–</b>
                <i>not on the map</i>
              </>
            )}
          </div>
          <div>
            <span>Village</span>
            <b>{villages}</b>
            <i>{block ? `${block.members.length} surveys` : onMap ? "LGD " + p.lgd : "from the document"}</i>
          </div>
          <div>
            <span>Taluk</span>
            <b>{p.taluk}</b>
            <i>{p.district}</i>
          </div>
          <div>
            <span>Report</span>
            <b>{rid.slice(3)}</b>
            <i>Reference</i>
          </div>
        </div>
        <Freshness items={fresh} />
      </div>
      <ScoreBlock n={sc.weightedTotal} level={sc.level} />
    </div>
  );
}
