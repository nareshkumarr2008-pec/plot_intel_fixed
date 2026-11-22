import { ownership } from "./ownership.js";
import { dmy } from "./dmy.js";
import { years } from "./years.js";

/**
 * "Checked and clear" / "Still open" lists. Each item is [headline, source], plain text.
 * Legacy built these inline in open().
 */
export function checklists(p, f) {
  const ec = f.ec,
    L = f.loans,
    rw = p.road_widening;
  const onMap = !!p.geometry;
  const clear = [],
    open = [];
  if (rw)
    (rw.status === "clear" ? clear : open).push(
      rw.status === "clear"
        ? ["No NH widening corridor on this survey", "NH centre lines + notices"]
        : [
            rw.status === "notified"
              ? "Named in a road acquisition notice"
              : `Inside ${rw.corridor.map((h) => h.road).join(", ")} widening corridor`,
            "Road widening check",
          ],
    );
  if (ec && L) {
    if (L.open_loans)
      open.push([`${L.open_loans} loan(s) with no release in the EC`, "Encumbrance certificate"]);
    else
      clear.push([
        ec.nil
          ? "Nil EC – no registered documents in the period"
          : "No open loan in the EC",
        `EC ${dmy(ec.from)} – ${dmy(ec.to)}`,
      ]);
    if (years(ec.from, ec.to) >= 30)
      clear.push([`EC covers ${years(ec.from, ec.to)} years`, `${ec.sro} SRO`]);
    else
      open.push([
        `EC covers only ${years(ec.from, ec.to)} years (30 recommended)`,
        `${ec.sro} SRO`,
      ]);
  } else open.push(["Encumbrance certificate not fetched", "tnreginet.gov.in"]);
  if (onMap) clear.push(["Boundary found on the TNGIS cadastral map", "TNGIS"]);
  else
    open.push([
      "Plot not on the map: boundary, area and road widening not checked",
      "This district is not loaded in PlotChoice",
    ]);
  (f.patta ? clear : open).push(
    f.patta
      ? [
          f.patta.source === "upload"
            ? "Patta read from the uploaded file"
            : f.patta.source === "tslr"
              ? "TSLR extract read (town land)"
              : f.patta.source === "tngis"
                ? "Patta read from TNGIS GI Viewer"
                : "Patta read from eservices",
          "Revenue Department",
        ]
      : ["Patta not read", "eservices.tn.gov.in or upload"],
  );
  if (p.water && p.water.status !== "not_loaded")
    (p.water.status === "clear" ? clear : open).push(
      p.water.status === "clear"
        ? [
            "No mapped water body on or next to the plot (map can miss small or dry tanks)",
            "Water bodies map",
          ]
        : [
            p.water.status === "inside"
              ? "Plot overlaps a water body"
              : `Within ${p.water.near_m} m of a water body`,
            "Water bodies map",
          ],
    );
  (f.fmb ? clear : open).push(
    f.fmb
      ? ["FMB sketch fetched", "Survey & Settlement Dept"]
      : ["FMB sketch not fetched", "eservices.tn.gov.in"],
  );
  {
    const o = ownership(f);
    if (o.match === true) clear.push(["Patta owner is the latest buyer in the EC", "Patta + EC"]);
    else if (o.match === false)
      open.push(["Patta owner differs from the latest buyer in the EC", "Patta + EC"]);
  }
  open.push(["Court cases, land use and approvals not checked by this tool", "—"]);
  return { clear, open };
}
