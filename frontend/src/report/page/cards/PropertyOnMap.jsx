import { fmtIN as fmt } from "../../../lib/format.js";
import { Card } from "../../bodies/ui/Card.jsx";
import { Kv } from "../../bodies/ui/Kv.jsx";
import { PlotSketch } from "../../bodies/PlotSketch.jsx";
import { T } from "../T.jsx";
import { areaUnits } from "../areaUnits.js";

// Property identification for a plot that is on the map: key facts + the neighbourhood sketch.
export function PropertyOnMap({ p, f }) {
  const { sqft, acres } = areaUnits(p);
  return (
    <Card ic="plot" title="Property identification" sub="Plot details and location" badge={T("TNGIS")}>
      <div className="two">
        <Kv
          rows={[
            [
              "Survey number",
              <>
                {p.survey_no}
                {f.tngis?.info?.subdiv ? (
                  <>
                    /{f.tngis.info.subdiv} <small>(sub-division from TNGIS)</small>
                  </>
                ) : p.subdiv ? (
                  "/" + p.subdiv
                ) : (
                  ""
                )}
              </>,
            ],
            [
              "ULPIN",
              f.tngis?.info?.ulpin ? (
                <>
                  {f.tngis.info.ulpin} <small>(unique land parcel ID)</small>
                </>
              ) : (
                ""
              ),
            ],
            [
              "Village",
              <>
                {p.village} <small>LGD {p.lgd}</small>
              </>,
            ],
            ["Taluk", p.taluk],
            ["District", p.district],
            [
              "Revenue codes",
              p.rev_codes?.district ? `${p.rev_codes.district} / ${p.rev_codes.taluk} / ${p.rev_codes.village}` : "",
            ],
            [
              "Area (map)",
              `${fmt(p.area_sqm)} m² · ${fmt(sqft)} sq ft · ${acres.toFixed(2)} acre · ${(acres * 100).toFixed(1)} cents`,
            ],
            ["Centre point", p.centroid.join(", ")],
            ["Neighbouring surveys", (p.neighbours || []).join(", ") || "–"],
          ]}
        />
        <figure className="sk">
          <div id="rSketch">
            <PlotSketch p={p} />
          </div>
          <figcaption>Plot and neighbouring surveys · TNGIS boundaries</figcaption>
        </figure>
      </div>
      <div className="m">
        Boundary and area are from the TNGIS digital cadastral map. They are an aid, not legal proof, and may
        differ from the recorded extent.
      </div>
    </Card>
  );
}
