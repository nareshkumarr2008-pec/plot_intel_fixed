import { fmtIN as fmt } from "../../lib/format.js";
import { ScoreBlock } from "../bodies/ui/ScoreBlock.jsx";
import { areaUnits } from "./areaUnits.js";

// Title block: survey heading, intro line, four key facts and the risk score.
export function Hero({ p, onMap, now, rid, sc }) {
  const { sqft, acres } = areaUnits(p);
  const surveyLabel = `${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""}`;
  return (
    <div className="hero">
      <div className="hl">
        <div className="eyebrow">PlotChoice land report · {p.district || "district not stated"} · Tamil Nadu</div>
        <h1>
          Survey {surveyLabel}, <em>{p.village}.</em>
        </h1>
        <p className="intro">
          {`S.No. ${surveyLabel}, ${p.village} village${p.all_surveys && p.all_surveys.includes(",") ? ` (surveys ${p.all_surveys})` : ""}${p.taluk ? `, ${p.taluk} taluk` : ""}${p.district ? `, ${p.district} district` : ""}. Built from ${onMap ? "government records" : "the uploaded document only (plot not on the map)"} on ${now.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}.`}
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
            <b>{p.village}</b>
            <i>{onMap ? "LGD " + p.lgd : "from the document"}</i>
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
      </div>
      <ScoreBlock n={sc.total} level={sc.level} />
    </div>
  );
}
