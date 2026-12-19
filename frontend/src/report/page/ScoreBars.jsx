import { CATEGORY_WEIGHTS } from "../logic/scoreConfig.js";

const CATEGORY_NOTES = {
  legal: "Patta / Chitta, EC, loans, court cases, Waqf, defence",
  records: "TNGIS, FMB sketch, TSLR, land type",
  environment: "Quarry, water, flood, groundwater, burial ground",
  infrastructure: "Aerodrome, railway, HT lines, road widening",
  market: "TASMAC, nearby facilities, guideline value",
};

export function ScoreBars({ categories }) {
  return (
    <div className="bars">
      {Object.entries(CATEGORY_WEIGHTS).map(([id, category]) => {
        const risk = categories?.[id]?.risk || 0;
        const cls = risk > 60 ? "h" : risk === 0 ? "z" : "";
        return (
          <div className="bar" key={id}>
            <div className="bt">
              <span>{category.name}</span>
              <i>{CATEGORY_NOTES[id]}</i>
              <b>
                {category.weight}<small>%</small>
              </b>
            </div>
            <div className="bk">
              <div style={{ width: `${risk}%` }} className={cls} />
            </div>
            <div className="category-risk">{risk}/100 category risk</div>
          </div>
        );
      })}
    </div>
  );
}
