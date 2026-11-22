import { fmtIN as fmt, kmText } from "../../lib/format.js";
import { years } from "./years.js";
import { dmy } from "./dmy.js";
import { ownership } from "./ownership.js";
import { restrictedLabels } from "./restrictedLabels.js";
import { kmTxt } from "./kmTxt.js";

// Returns { headline, summary, to_confirm: [{title, detail, source}], next_steps: [string], written_by }.
// All plain text (no markup).
export function ruleText(p, f, sc) {
  const ec = f.ec,
    L = f.loans,
    rw = p.road_widening;
  const acres = (p.area_sqm / 4046.86).toFixed(2);
  const s = [
    p.geometry
      ? `Survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""} in ${p.village} village, ${p.taluk} taluk, ${p.district} district, covers about ${fmt(p.area_sqm * 10.7639)} sq ft (${acres} acre) as drawn on the TNGIS map.`
      : `Survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""} in ${p.village} village${p.district ? ", " + p.district + " district" : ""}, as stated in the uploaded document. The plot is not on the PlotChoice map, so its boundary, area and road widening were not checked.`,
  ];
  const toc = [],
    steps = [];
  if (ec) {
    const yrs = years(ec.from, ec.to);
    if (ec.nil)
      s.push(
        `The encumbrance certificate from ${ec.sro} SRO for ${dmy(ec.from)} to ${dmy(ec.to)} (${yrs} years) shows no registered documents.`,
      );
    else
      s.push(
        `The encumbrance certificate from ${ec.sro} SRO for ${dmy(ec.from)} to ${dmy(ec.to)} (${yrs} years) lists ${L?.entries?.length ?? "several"} document(s).`,
      );
    if (L?.open_loans) {
      s.push(
        `${L.open_loans} loan document(s) have no matching receipt or release in the EC, so they may still be open.`,
      );
      (L.loans || [])
        .filter((l) => l.status === "open")
        .forEach((l) =>
          toc.push({
            title: `Loan ${l.doc_no} has no release`,
            detail: `${l.nature}${l.amount ? " for ₹" + l.amount : ""} registered ${l.date || ""}. No receipt or release naming it was found in this EC.`,
            source: "Encumbrance certificate",
          }),
        );
      steps.push(
        "Ask the seller for the loan closure letter and the registered receipt/release for each open loan.",
      );
    } else if (L?.loans?.length) s.push("Every loan in the EC has a matching receipt or release.");
    else if (!ec.nil) s.push("No loan (mortgage) documents were found in it.");
    if (ec.nil)
      toc.push({
        title: "Nil EC – confirm the village and SRO",
        detail: `A nil EC can also mean the land is registered under another village or SRO name than “${ec.reg_village}” at ${ec.sro}.`,
        source: "Encumbrance certificate",
      });
  } else {
    s.push(
      "The encumbrance certificate has not been fetched yet, so loans and past sales are not checked.",
    );
    steps.push("Fetch the EC for at least 30 years and check it for loans.");
  }
  if (rw?.status === "notified") {
    s.push("This survey is named in a road acquisition notice.");
    toc.push({
      title: "Road acquisition notice",
      detail:
        "The survey number appears in a gazette notice for road widening. Part or all of the land may be acquired.",
      source: "Gazette notices",
    });
  } else if (rw?.status === "corridor") {
    const h = rw.corridor[0];
    s.push(
      `Part of the plot lies inside the modelled widening corridor of ${h.road} (${h.pct_60}% within a 60 m right of way).`,
    );
    toc.push({
      title: `${h.road} widening corridor`,
      detail: `${fmt(h.area_60_m2)} m² of the plot is within 30 m of the highway centre line. This is a model, not a notice.`,
      source: "NH centre lines (modelled corridor)",
    });
    steps.push("Check NHAI / Highways Department 3A, 3D or Section 15 notices for this village.");
  } else if (rw) s.push("No national-highway widening corridor touches this survey.");
  if (!p.geometry)
    steps.push(
      "Check road widening and the boundary on the TNGIS GI Viewer, or add this district to PlotChoice.",
    );
  if (!f.patta) {
    s.push("Patta (owner and land type) has not been read yet.");
    steps.push("Read the patta and confirm the seller is the patta holder for this survey.");
  }
  {
    const o = ownership(f);
    if (o.match === false) {
      s.push("The Patta owner is not the buyer in the latest transfer shown in the EC.");
      toc.push({
        title: "Patta and EC owners differ",
        detail:
          "The Patta is in a different name from the latest buyer in the EC. The Patta transfer (mutation) may be pending, or a sale may be unregistered.",
        source: "Patta + Encumbrance certificate",
      });
      steps.push(
        "Ask the seller for the patta transfer order, or apply for mutation before registration.",
      );
    } else if (o.match === true) s.push("The Patta owner matches the latest buyer in the EC.");
  }
  {
    const A = f.areg?.land;
    if (A?.verdict === "restricted") {
      const l = restrictedLabels(A).join(", ");
      s.push(`The A-Register classifies this survey as ${l.toLowerCase()}.`);
      toc.push({
        title: `A-Register: ${l}`,
        detail:
          "Temple, water-body and poramboke land usually cannot be sold privately. Confirm on the A-Register extract and with the Tahsildar before paying anything.",
        source: "A-Register (eservices.tn.gov.in)",
      });
      steps.push(
        "Get the A-Register extract certified by the Village Administrative Officer / Tahsildar.",
      );
    } else if (A?.verdict === "private")
      s.push("The A-Register shows this survey as private (ryotwari) land.");
    else if (!f.areg)
      steps.push(
        "Check the A-Register to confirm the land is not temple, water-body or poramboke land.",
      );
  }
  {
    const W = p.water;
    if (W?.status === "inside") {
      const x = W.inside[0];
      s.push(
        `On the map the plot overlaps ${x.name ? x.name + " (" + x.kind + ")" : "a " + x.kind} by about ${fmt(x.overlap_m2)} m² (${x.pct}%).`,
      );
      toc.push({
        title: "Plot overlaps a water body",
        detail: `${x.pct}% of the plot lies inside a mapped ${x.kind}. Water bodies cannot be bought or built on; boundaries on the map can be off by a few metres, so confirm with the FMB and A-Register.`,
        source: W.source,
      });
      steps.push(
        "Compare the FMB sketch with the water body edge on the ground, and check the A-Register classification.",
      );
    } else if (W?.status === "near")
      s.push(
        `A ${W.near[0].kind} is ${W.near[0].distance_m} m from the plot; buffer rules around tanks and channels can limit building.`,
      );
    else if (W?.status === "clear") s.push("No mapped water body is on or next to the plot.");
    const P = p.power,
      B = p.burial;
    if (P?.status === "crosses") {
      const x = P.crosses[0];
      s.push(`An HT power line${x.kv ? " (" + x.kv + " kV)" : ""} passes over the plot.`);
      toc.push({
        title: "HT power line over the plot",
        detail: `About ${x.length_m} m of ${x.kv ? x.kv + " kV " : ""}line crosses the plot${P.towers_on_plot ? " and a tower stands on it" : ""}. No construction is allowed under the line or inside its safety corridor.`,
        source: P.source,
      });
      steps.push(
        "Ask TANGEDCO / TANTRANSCO for the line's voltage and safety corridor before planning any building.",
      );
    } else if (P?.status === "corridor") {
      const x = P.corridor[0];
      s.push(`The plot is ${x.distance_m} m from an HT power line, inside its usual safety corridor.`);
      toc.push({
        title: "Inside an HT line safety corridor",
        detail: `${x.kv ? x.kv + " kV " : ""}line ${x.distance_m} m away; its usual corridor is about ${x.corridor_m} m each side. Building near it is restricted.`,
        source: P.source,
      });
    }
    if (B?.status === "inside") {
      s.push("On the map the plot overlaps a burial ground.");
      toc.push({
        title: "Plot overlaps a burial ground",
        detail:
          "A mapped burial ground or crematorium overlaps the plot. Confirm with the A-Register classification and on site.",
        source: B.source,
      });
    } else if (B?.status === "near") s.push(`A burial ground is within ${B.near_m} m of the plot.`);
    for (const w of p.nearby?.warnings || []) {
      s.push(
        `${w.label} ${w.inside ? "touches the plot" : "about " + kmTxt(w.m / 1000) + " away"}.`,
      );
      if (w.cat === "landfill")
        toc.push({
          title: `Landfill / dump yard ${w.inside ? "next to the plot" : kmTxt(w.m / 1000) + " away"}`,
          detail:
            "Landfills bring smell, flies, groundwater risk and lower resale value. Visit at different times of day.",
          source: p.nearby.source,
        });
    }
    const G = p.groundwater;
    if (G?.status === "ok")
      s.push(
        `Groundwater at the nearest observation wells is about ${G.avg_depth_m} m below ground (${G.band}).`,
      );
    const T = p.tasmac;
    if (T?.status === "ok") {
      const n = T.nearest;
      s.push(
        n.on_plot
          ? "A TASMAC shop is mapped on the plot."
          : `The nearest operating TASMAC shop is ${kmText(n.distance_m)} ${n.direction} of the plot boundary in a straight line${n.conf !== "ok" ? " (the position of that shop is in doubt)" : ""}.`,
      );
    } else if (T?.status === "none_near")
      s.push(`No operating TASMAC shop is mapped within ${T.look_m / 1000} km of the plot.`);
  }
  {
    const Q = f.waqf;
    if (Q?.status === "waqf") {
      s.push("The survey is listed in the Tamil Nadu Waqf Board's lands list.");
      toc.push({
        title: "Listed as Waqf land",
        detail: `${(Q.matches || []).map((m) => (m.waqf_name_en || m.waqf_name) + " (ID " + m.waqf_id + ")").join(", ")} lists survey ${Q.searched?.survey_no} in ${Q.searched?.village}. Waqf property cannot be sold; get a written clearance from the Waqf Board.`,
        source: Q.source,
      });
      steps.push("Write to the Tamil Nadu Waqf Board for a no-objection / clearance on this survey.");
    } else if (Q?.status === "check")
      toc.push({
        title: "Possible Waqf land entry",
        detail:
          "A Waqf institution lists the same survey number here with a different sub-division, or the village could not be compared. Check the entry on tnwb.tn.gov.in.",
        source: Q.source,
      });
    else if (Q?.status === "clear") s.push("The survey is not in the Waqf Board's lands list.");
    else if (!Q) steps.push("Check the Tamil Nadu Waqf Board lands list for this survey.");
  }
  if (!f.fmb)
    steps.push("Get the FMB sketch and compare its measurements with the plot on the ground.");
  steps.push("Search court cases and confirm land use / approvals before paying an advance.");
  const headline =
    sc.level === "HIGH"
      ? "Resolve the issues below before paying"
      : sc.level === "MEDIUM"
        ? "Proceed with caution"
        : "No blocking issue in the records checked";
  return {
    headline,
    summary: s.join(" "),
    to_confirm: toc,
    next_steps: steps,
    written_by: "",
  };
}
