import { Card } from "../../bodies/ui/Card.jsx";
import { Kv } from "../../bodies/ui/Kv.jsx";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { T } from "../T.jsx";

// Property identification for a plot that is only known from an uploaded document.
export function PropertyOffMap({ p }) {
  return (
    <Card ic="plot" title="Property identification" sub="From the uploaded document" badge={T("Not on map", "grey")}>
      <Kv
        rows={[
          ["Survey number", p.survey_no + (p.subdiv ? "/" + p.subdiv : "")],
          ["All surveys in the document", p.all_surveys && p.all_surveys.includes(",") ? p.all_surveys : ""],
          [
            "Village",
            <>
              {p.village || "–"}
              {p.village_en ? <small> ({p.village_en})</small> : ""}
            </>,
          ],
          ["Taluk", p.taluk || "–"],
          ["District", p.district || "–"],
          ["Registration office", p.sro ? p.sro + " SRO" : ""],
        ]}
      />
      <NotChecked what="boundary, area and neighbouring surveys – this plot's district is not loaded on the PlotChoice map" />
    </Card>
  );
}
