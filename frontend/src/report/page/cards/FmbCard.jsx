import { Card } from "../../bodies/ui/Card.jsx";
import { NotChecked } from "../../bodies/ui/NotChecked.jsx";
import { dmy } from "../../logic.js";
import { T } from "../T.jsx";

export function FmbCard({ f }) {
  const body = f.fmb ? (
    <>
      <div className="src">
        Source: Survey &amp; Settlement Department{f.fmb.source === "tngis" ? " (via TNGIS GI Viewer)" : ""} · fetched{" "}
        {dmy(f.fmb.when)}
      </div>
      <div className="noprint">
        <a className="text-link" href={f.fmb.pdf_url} target="_blank" rel="noreferrer">
          Open the FMB sketch
        </a>
      </div>
    </>
  ) : (
    <NotChecked what="FMB sketch" />
  );
  return (
    <Card ic="ruler" title="Field measurement sketch" sub="FMB" badge={f.fmb ? T("Fetched", "ok") : T("Not checked", "grey")}>
      {body}
    </Card>
  );
}
