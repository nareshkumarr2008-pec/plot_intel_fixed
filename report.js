/* PlotChoice land report – a summary of everything we know about one plot.
 *
 * Built from: the plot (TNGIS boundary), road-widening check, EC + loans (if fetched),
 * Patta / FMB (if fetched). Anything not fetched is shown as "Not checked", never as clean.
 * The summary paragraph, "to confirm" items and next steps are written by AI
 * (/api/docs/report/summary) from facts only – no owner names are sent. Without an AI key the
 * report uses its own wording.
 *
 * LandReport.open() – opens the report for the current plot. "Download PDF" uses the browser's
 * print dialog (Save as PDF).
 */
const LandReport = (() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const fmt = (n) => Math.round(n).toLocaleString("en-IN");
  let getParcel = () => null,
    getFacts = () => ({});

  // ---------------- scoring (higher = more risk, like LandLens) ----------------
  function score(p, f) {
    const cats = [];
    const ec = f.ec,
      L = f.loans,
      rw = p.road_widening;

    let enc = 15,
      encNote = "EC not fetched";
    if (ec && L) {
      const open = L.open_loans || 0;
      enc = open
        ? Math.min(30, 20 + 5 * (open - 1))
        : L.unmatched_closers?.length
          ? 3
          : ec.nil
            ? 3
            : 0;
      encNote = open
        ? `${open} open loan${open > 1 ? "s" : ""}`
        : ec.nil
          ? "nil EC"
          : "no open loan";
    } else if (ec) {
      enc = 10;
      encNote = "loan check not done";
    }
    cats.push({ name: "Encumbrance", pts: enc, max: 30, note: encNote });

    let r = 10,
      rNote = "not checked";
    if (rw) {
      if (rw.status === "notified") {
        r = 30;
        rNote = "notified for acquisition";
      } else if (rw.status === "corridor") {
        const pct = Math.max(...rw.corridor.map((h) => h.pct_60 || 0), 0);
        r = Math.min(28, 12 + Math.round(pct * 0.16));
        rNote = `${pct}% inside NH corridor`;
      } else {
        r = 0;
        rNote = "clear";
      }
    }
    cats.push({ name: "Road widening", pts: r, max: 30, note: rNote });

    cats.push({
      name: "Title / Patta",
      pts: f.patta ? 0 : 10,
      max: 20,
      note: f.patta ? "patta read" : "patta not fetched",
    });
    cats.push({
      name: "Boundary / FMB",
      pts: f.fmb ? 0 : 5,
      max: 10,
      note: f.fmb ? "FMB fetched" : "FMB not fetched",
    });

    let cov = 10,
      covNote = "no EC";
    if (ec) {
      const yrs = years(ec.from, ec.to);
      cov = yrs >= 30 ? 0 : yrs >= 13 ? 3 : 6;
      covNote = `${yrs} years searched`;
    }
    cats.push({ name: "EC coverage", pts: cov, max: 10, note: covNote });

    const total = cats.reduce((a, c) => a + c.pts, 0);
    const level = total >= 50 ? "HIGH" : total >= 25 ? "MEDIUM" : "LOW";
    return { cats, total, level };
  }
  const years = (a, b) =>
    a && b
      ? Math.max(0, Math.round((new Date(b) - new Date(a)) / 3.15576e10))
      : 0;
  const dmy = (iso) => {
    if (!iso) return "";
    const d = new Date(iso);
    return isNaN(d)
      ? iso
      : d.toLocaleDateString("en-GB", {
          day: "2-digit",
          month: "short",
          year: "numeric",
        });
  };

  // ---------------- facts (what is sent to the AI – no names) ----------------
  function factsForAI(p, f, sc) {
    const L = f.loans,
      ec = f.ec,
      rw = p.road_widening || {};
    const count = {};
    (L?.entries || []).forEach(
      (e) => (count[e.kind || "other"] = (count[e.kind || "other"] || 0) + 1),
    );
    return {
      plot: {
        district: p.district,
        taluk: p.taluk,
        village: p.village,
        survey_no: p.survey_no,
        sub_division: p.subdiv || "",
        area_sq_m: Math.round(p.area_sqm),
        area_sq_ft: Math.round(p.area_sqm * 10.7639),
        area_acres: +(p.area_sqm / 4046.86).toFixed(2),
        neighbouring_surveys: p.neighbours,
        boundary_source: "TNGIS digital cadastral map",
      },
      encumbrance_certificate: ec
        ? {
            fetched: true,
            registration_office: `${ec.sro} SRO, ${ec.reg_district}`,
            registration_village: ec.reg_village,
            period: `${dmy(ec.from)} to ${dmy(ec.to)}`,
            years: years(ec.from, ec.to),
            nil_ec: ec.nil,
            documents_found: L?.entries?.length ?? null,
            documents_by_type: count,
            loans: (L?.loans || []).map((l) => ({
              doc_no: l.doc_no,
              date: l.date,
              type: l.nature,
              amount: l.amount,
              status: l.status,
              closed_by: l.closed_by,
            })),
            receipts_without_matching_loan: L?.unmatched_closers || [],
            read_by: L?.method || "",
          }
        : { fetched: false },
      road_widening: {
        status: rw.status || "not checked",
        corridors: (rw.corridor || []).map((h) => ({
          road: h.road,
          distance_m: h.distance_m,
          pct_in_60m_row: h.pct_60,
          area_in_60m_row_sq_m: h.area_60_m2,
        })),
        notices: (rw.notices || []).map((n) => ({
          project: n.project,
          act: n.act_section,
          notification: n.notification_no,
          date: n.date,
        })),
        nearest_nh: rw.nearest_nh || null,
        method: rw.method || "",
        sources: rw.sources_checked || [],
      },
      patta: { fetched: !!f.patta },
      fmb_sketch: { fetched: !!f.fmb },
      not_checked_by_this_tool: [
        "court cases",
        "land use / zoning approvals",
        "government / temple / waqf land registers",
        "guideline value",
      ],
      risk_score: {
        total: sc.total,
        level: sc.level,
        parts: sc.cats.map((c) => `${c.name} ${c.pts}/${c.max} (${c.note})`),
      },
    };
  }

  // ---------------- wording when no AI is available ----------------
  function ruleText(p, f, sc) {
    const ec = f.ec,
      L = f.loans,
      rw = p.road_widening;
    const acres = (p.area_sqm / 4046.86).toFixed(2);
    const s = [
      `Survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""} in ${p.village} village, ${p.taluk} taluk, ${p.district} district, covers about ${fmt(p.area_sqm * 10.7639)} sq ft (${acres} acre) as drawn on the TNGIS map.`,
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
      } else if (L?.loans?.length)
        s.push("Every loan in the EC has a matching receipt or release.");
      else if (!ec.nil)
        s.push("No loan (mortgage) documents were found in it.");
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
      steps.push(
        "Check NHAI / Highways Department 3A, 3D or Section 15 notices for this village.",
      );
    } else if (rw)
      s.push("No national-highway widening corridor touches this survey.");
    if (!f.patta) {
      s.push("Patta (owner and land type) has not been read yet.");
      steps.push(
        "Read the patta and confirm the seller is the patta holder for this survey.",
      );
    }
    if (!f.fmb)
      steps.push(
        "Get the FMB sketch and compare its measurements with the plot on the ground.",
      );
    steps.push(
      "Search court cases and confirm land use / approvals before paying an advance.",
    );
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

  // ---------------- small pieces ----------------
  // Line icons (Form / Field style: 20px, no fill, 1.6 stroke, round caps)
  const ICONS = {
    plot: '<path d="M4 20 9 4l6 3 5-3-3 16-6-3z"/><path d="M9 4l2 13M15 7l-4 10"/>',
    coin: '<circle cx="12" cy="12" r="8"/><path d="M9 9h6M9 12h6M11 9c3 0 3 6-2 6l5 3"/>',
    road: '<path d="M8 3 5 21M16 3l3 18M12 4v3M12 10v3M12 16v3"/>',
    doc: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
    ruler:
      '<path d="M4 16 16 4l4 4L8 20z"/><path d="M8 12l2 2M11 9l2 2M14 6l2 2"/>',
    spark:
      '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    check: '<path d="m5 12 4 4 10-10"/>',
    alert: '<path d="M12 4 2.5 20h19z"/><path d="M12 10v4M12 17v.5"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',
    down: '<path d="M12 4v12M6 11l6 6 6-6M5 20h14"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    open: '<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',
  };
  const icon = (n, cls = "") =>
    `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
  const scoreBlock = (
    n,
    level,
  ) => `<div class="score ${level.toLowerCase()}"><div class="eyebrow">Risk score</div>
      <div class="sn">${n}<small>/100</small></div><div class="sl">${level} risk</div>
      <div class="sbar"><span style="width:${Math.min(100, n)}%"></span></div></div>`;
  const tag = (t, cls = "") => `<span class="tag ${cls}">${esc(t)}</span>`;
  // section: eyebrow + editorial H2 (last word in Georgia italic) + optional status tag
  const card = (ic, title, sub, body, badge = "") => {
    const w = title.split(" "),
      last = w.pop();
    return `<section class="rsec"><div class="sh"><div class="si">${icon(ic)}</div><div class="st">
      ${sub ? `<div class="eyebrow">${esc(sub)}</div>` : ""}<h2>${esc(w.join(" "))} <em>${esc(last)}</em></h2></div>
      ${badge ? `<div class="sb">${badge}</div>` : ""}</div><div class="sc">${body}</div></section>`;
  };
  const kv = (rows) =>
    `<dl class="kv">${rows
      .filter((r) => r[1] !== undefined && r[1] !== "")
      .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`)
      .join("")}</dl>`;
  const notChecked = (what) =>
    `<div class="nc"><b>Not checked</b> ${esc(what)}. Shown here so a gap is not read as a clean result.</div>`;

  // plot sketch: the plot and its neighbours, drawn from the map's own boundaries
  async function sketch(p) {
    const ring0 = (
      p.geometry.type === "Polygon"
        ? p.geometry.coordinates
        : p.geometry.coordinates[0]
    )[0];
    let [x0, y0, x1, y1] = [180, 90, -180, -90];
    ring0.forEach(([x, y]) => {
      x0 = Math.min(x0, x);
      y0 = Math.min(y0, y);
      x1 = Math.max(x1, x);
      y1 = Math.max(y1, y);
    });
    const pad = Math.max(x1 - x0, y1 - y0) * 0.9 + 0.0004;
    const bb = [x0 - pad, y0 - pad, x1 + pad, y1 + pad];
    let feats = [];
    try {
      const r = await fetch(`/api/parcels?bbox=${bb.join(",")}`);
      feats = (await r.json()).features || [];
    } catch (e) {
      /* draw the plot alone */
    }
    if (!feats.some((f) => f.id === p.id))
      feats.push({
        id: p.id,
        properties: { s: p.survey_no },
        geometry: p.geometry,
      });
    const W = 520,
      H = 360,
      k = Math.cos((((y0 + y1) / 2) * Math.PI) / 180);
    const sx = W / ((bb[2] - bb[0]) * k),
      sy = H / (bb[3] - bb[1]),
      sc = Math.min(sx, sy);
    const X = (x) => (x - bb[0]) * k * sc + (W - (bb[2] - bb[0]) * k * sc) / 2,
      Y = (y) => H - (y - bb[1]) * sc - (H - (bb[3] - bb[1]) * sc) / 2;
    const paths = [],
      labels = [];
    for (const f of feats) {
      const polys =
        f.geometry.type === "Polygon"
          ? [f.geometry.coordinates]
          : f.geometry.coordinates;
      const d = polys
        .map((poly) =>
          poly
            .map(
              (r) =>
                "M" +
                r
                  .map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`)
                  .join("L") +
                "Z",
            )
            .join(""),
        )
        .join("");
      const me = f.id === p.id;
      paths.push(`<path d="${d}" class="${me ? "me" : "nb"}"/>`);
      const r0 = polys[0][0];
      let cx = 0,
        cy = 0;
      r0.forEach(([x, y]) => {
        cx += x;
        cy += y;
      });
      cx = X(cx / r0.length);
      cy = Y(cy / r0.length);
      if (cx > 8 && cx < W - 8 && cy > 8 && cy < H - 8)
        labels.push(
          `<text x="${cx.toFixed(1)}" y="${cy.toFixed(1)}" class="${me ? "lme" : "lnb"}">${esc(f.properties?.s ?? "")}</text>`,
        );
    }
    return `<svg viewBox="0 0 ${W} ${H}" class="sketch"><rect width="${W}" height="${H}" class="bg"/>${paths.join("")}${labels.join("")}
      <g transform="translate(${W - 28},26)"><path d="M0,-14 L6,4 L0,0 L-6,4Z" class="na"/><text y="16" class="nt">N</text></g></svg>`;
  }

  // ---------------- the report ----------------
  async function open(opts = {}) {
    const p = getParcel();
    if (!p) return alert("Click a plot on the map first.");
    const f = getFacts() || {};
    // Run fully: no EC yet for this plot (or it was for another survey) -> fetch it first.
    // Road widening is already part of the plot. The report opens by itself once EC + loans are done.
    const ecOk =
      f.ec &&
      String(f.ec.survey).trim() === String(p.survey_no).trim() &&
      f.loans;
    if (!opts.force && !ecOk && typeof Docs !== "undefined" && Docs.openEC) {
      Docs.openEC({ forReport: true });
      return;
    }
    const sc = score(p, f);
    const t = ruleText(p, f, sc);
    const now = new Date();
    const rid = `LV-${now.toISOString().slice(0, 10).replace(/-/g, "")}-${p.id}`;
    const ec = f.ec,
      L = f.loans,
      rw = p.road_widening;
    const title = `Survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""}, ${p.village}`;
    const sqft = p.area_sqm * 10.7639,
      acres = p.area_sqm / 4046.86;

    // checked & clear / still open
    const clear = [],
      open = [];
    if (rw)
      (rw.status === "clear" ? clear : open).push(
        rw.status === "clear"
          ? [
              "No NH widening corridor on this survey",
              "NH centre lines + notices",
            ]
          : [
              rw.status === "notified"
                ? "Named in a road acquisition notice"
                : `Inside ${rw.corridor.map((h) => h.road).join(", ")} widening corridor`,
              "Road widening check",
            ],
      );
    if (ec && L) {
      if (L.open_loans)
        open.push([
          `${L.open_loans} loan(s) with no release in the EC`,
          "Encumbrance certificate",
        ]);
      else
        clear.push([
          ec.nil
            ? "Nil EC – no registered documents in the period"
            : "No open loan in the EC",
          `EC ${dmy(ec.from)} – ${dmy(ec.to)}`,
        ]);
      if (years(ec.from, ec.to) >= 30)
        clear.push([
          `EC covers ${years(ec.from, ec.to)} years`,
          `${ec.sro} SRO`,
        ]);
      else
        open.push([
          `EC covers only ${years(ec.from, ec.to)} years (30 recommended)`,
          `${ec.sro} SRO`,
        ]);
    } else
      open.push(["Encumbrance certificate not fetched", "tnreginet.gov.in"]);
    clear.push(["Boundary found on the TNGIS cadastral map", "TNGIS"]);
    (f.patta ? clear : open).push(
      f.patta
        ? ["Patta read from eservices", "Revenue Department"]
        : ["Patta not read", "eservices.tn.gov.in"],
    );
    (f.fmb ? clear : open).push(
      f.fmb
        ? ["FMB sketch fetched", "Survey & Settlement Dept"]
        : ["FMB sketch not fetched", "eservices.tn.gov.in"],
    );
    open.push([
      "Court cases, land use and approvals not checked by this tool",
      "—",
    ]);

    const verdictCls =
      sc.level === "HIGH" ? "bad" : sc.level === "MEDIUM" ? "warn" : "good";
    const verdictIcon = sc.level === "LOW" ? icon("check") : icon("alert");

    // EC section
    let ecBody;
    if (!ec)
      ecBody = notChecked(
        "the encumbrance certificate was not fetched for this plot",
      );
    else {
      const yrs = years(ec.from, ec.to),
        docs = L?.entries || [],
        loans = L?.loans || [];
      const mismatch = String(ec.survey).trim() !== String(p.survey_no).trim();
      ecBody =
        (mismatch
          ? `<div class="alert warn"><b>This EC was searched for survey ${esc(ec.survey)}, but this plot is survey ${esc(p.survey_no)}.</b> Fetch the EC again for this survey before relying on it.</div>`
          : "") +
        `<div class="src">Source: Tamil Nadu Registration Department (tnreginet.gov.in) · ${esc(ec.sro)} SRO, ${esc(ec.reg_district)} · village “${esc(ec.reg_village)}”</div>
        <div class="stats"><div><b>${yrs}</b><span>Years covered</span></div><div><b>${docs.length}</b><span>Documents</span></div>
          <div><b>${loans.length}</b><span>Loans found</span></div><div class="${L?.open_loans ? "sbad" : "sgood"}"><b>${L?.open_loans ?? "–"}</b><span>Open loans</span></div></div>
        <p class="lead">${
          ec.nil
            ? `TNREGINET returned: “${esc(ec.message || "No Documents registered during the Search Period.")}” for survey ${esc(ec.survey)} from ${dmy(ec.from)} to ${dmy(ec.to)}.`
            : `EC searched for survey ${esc(ec.survey)}${ec.subdiv ? "/" + esc(ec.subdiv) : ""} from ${dmy(ec.from)} to ${dmy(ec.to)}. ${esc(L?.verdict || "")}`
        }</p>
        ${
          loans.length
            ? `<h4>Mortgage details</h4><table class="tb"><tr><th>Doc no</th><th>Date</th><th>Type</th><th>Lender</th><th>Amount</th><th>Status</th></tr>
          ${loans
            .map(
              (
                l,
              ) => `<tr><td>${esc(l.doc_no)}</td><td>${esc(l.date)}</td><td>${esc(l.nature)}</td><td>${esc(l.claimant || "–")}</td><td>${l.amount ? "₹" + esc(l.amount) : "–"}</td>
          <td>${l.status === "open" ? tag("Open", "bad") : tag("Released · " + l.closed_by.join(", "), "ok")}</td></tr>`,
            )
            .join("")}</table>`
            : ""
        }
        ${
          docs.length
            ? `<h4>Transaction details</h4><table class="tb"><tr><th>Doc no</th><th>Date</th><th>Type</th><th>From</th><th>To</th><th>Consideration</th></tr>
          ${docs.map((d) => `<tr><td>${esc(d.doc_no)}</td><td>${esc(d.date)}</td><td>${esc(d.nature)}</td><td>${esc(d.executant || "–")}</td><td>${esc(d.claimant || "–")}</td><td>${d.amount ? "₹" + esc(d.amount) : "–"}</td></tr>`).join("")}</table>`
            : ""
        }
        ${L?.unmatched_closers?.length ? `<div class="nc">Receipts/releases that name no loan in this EC (may close a loan registered before the EC period): ${esc(L.unmatched_closers.join(", "))}</div>` : ""}
        ${ec.download_url ? `<div class="noprint"><a class="text-link" href="${esc(ec.download_url)}" target="_blank">Open the EC PDF</a></div>` : ""}
        <div class="m">EC read by ${esc(L?.method === "rules" ? "rules on this computer" : L?.method || "–")}. A loan counts as released only when a receipt/release in this EC names its document number.</div>`;
    }

    // road widening section
    let rwBody;
    if (!rw) rwBody = notChecked("road widening");
    else if (rw.status === "notified")
      rwBody =
        `<div class="alert bad"><b>Notified for road acquisition</b></div>` +
        rw.notices
          .map(
            (n) =>
              `<div class="row">Survey <b>${esc(n.survey_no)}</b> · ${esc(n.project || "")} · ${esc(n.act_section || "")} · ${esc(n.notification_no || "")} (${esc(n.date || "")})${n.area_to_acquire_m2 ? ` · <b>${fmt(n.area_to_acquire_m2)} m²</b> to acquire` : ""}</div>`,
          )
          .join("");
    else if (rw.status === "corridor")
      rwBody = `<div class="alert warn"><b>Inside a highway widening corridor (modelled)</b></div><table class="tb"><tr><th>Road</th><th>From centre line</th><th>Inside 60 m ROW</th><th>Inside 45 m ROW</th></tr>${rw.corridor.map((h) => `<tr><td>${esc(h.road)}</td><td>${h.distance_m} m</td><td>${fmt(h.area_60_m2)} m² (${h.pct_60}%)</td><td>${fmt(h.area_45_m2)} m²</td></tr>`).join("")}</table><div class="m">${esc(rw.method || "")}</div>`;
    else
      rwBody = `<div class="alert good"><b>No national-highway widening corridor on this survey</b></div>${rw.nearest_nh ? `<div class="row">Nearest national highway: ${esc(rw.nearest_nh.road)}, ${(rw.nearest_nh.distance_m / 1000).toFixed(1)} km away</div>` : ""}`;
    if (rw)
      rwBody += `<div class="src">Checked: ${esc((rw.sources_checked || []).join(" · "))}. State highways and master-plan roads are not included yet.</div>`;

    // patta / fmb
    let pattaBody = notChecked(
      "patta / chitta (eservices.tn.gov.in limits how often it can be read)",
    );
    if (f.patta) {
      const fl = Object.entries(f.patta.fields || {});
      pattaBody =
        `<div class="src">Source: Revenue Department (eservices.tn.gov.in) · read ${dmy(f.patta.when)}</div>` +
        (fl.length ? kv(fl.map(([k, v]) => [k, esc(v)])) : "") +
        ((f.patta.rows || []).filter((r) => Array.isArray(r) && r.length > 2)
          .length
          ? `<table class="tb">${f.patta.rows
              .filter((r) => r.length > 2)
              .map(
                (r) =>
                  `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`,
              )
              .join("")}</table>`
          : "");
    }
    const fmbBody = f.fmb
      ? `<div class="src">Source: Survey & Settlement Department · fetched ${dmy(f.fmb.when)}</div><div class="noprint"><a class="text-link" href="${esc(f.fmb.pdf_url)}" target="_blank">Open the FMB sketch</a></div>`
      : notChecked("FMB sketch");

    const html = `
    <div class="rbar noprint"><div class="brand">Plot<span class="slash">Choice</span></div>
      <span id="rAi" class="ai">${icon("spark")} AI is writing the summary…</span>
      <button type="button" class="circle" id="rTheme" aria-pressed="false" aria-label="Switch to dark theme">${icon("sun")}</button>
      <button type="button" class="btn btn-blue" onclick="window.print()">${icon("down")}Download PDF</button>
    </div>
    <div class="paper">
      <div class="hero">
        <div class="hl">
          <div class="eyebrow">PlotChoice land report · ${esc(p.district)} · Tamil Nadu</div>
          <h1>Survey ${esc(p.survey_no)}${p.subdiv ? "/" + esc(p.subdiv) : ""}, <em>${esc(p.village)}.</em></h1>
          <p class="intro">S.No. ${esc(p.survey_no)}${p.subdiv ? "/" + esc(p.subdiv) : ""}, ${esc(p.village)} village, ${esc(p.taluk)} taluk, ${esc(p.district)} district. Built from government records on ${now.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}.</p>
          <div class="facts"><div><span>Area</span><b>${fmt(sqft)} sq ft</b><i>${acres.toFixed(2)} acre</i></div>
            <div><span>Village</span><b>${esc(p.village)}</b><i>LGD ${esc(p.lgd)}</i></div>
            <div><span>Taluk</span><b>${esc(p.taluk)}</b><i>${esc(p.district)}</i></div>
            <div><span>Report</span><b>${rid.slice(3)}</b><i>Reference</i></div></div>
        </div>
        ${scoreBlock(sc.total, sc.level)}
      </div>

      <div class="bars">${sc.cats
        .map(
          (
            c,
          ) => `<div class="bar"><div class="bt"><span>${esc(c.name)}</span><i>${esc(c.note)}</i><b>${c.pts}<small>/${c.max}</small></b></div>
          <div class="bk"><div style="width:${((c.pts / c.max) * 100).toFixed(0)}%" class="${c.pts === 0 ? "z" : c.pts / c.max > 0.6 ? "h" : ""}"></div></div></div>`,
        )
        .join("")}</div>

      <section class="verdict ${verdictCls}"><div class="vi">${verdictIcon}</div><div>
        <div class="eyebrow">Verdict</div><h2 id="rHead">${esc(t.headline)}</h2><p id="rSum">${esc(t.summary)}</p>
        <div class="m">Automated report from government records. It has not been reviewed or signed by an advocate.</div></div></section>

      <section class="rsec"><div class="sh"><div class="si">${icon("spark")}</div><div class="st"><div class="eyebrow">What the records show</div><h2>Land <em>analysis</em></h2></div>
        <div class="sb">${tag(sc.level + " risk", verdictCls)}${tag(clear.length + " passed")}${tag(open.length + " open", "warn")}</div></div>
        <div class="sc"><h4>To confirm <span class="cnt" id="rTocN">${t.to_confirm.length}</span></h4><div id="rToc">${tocHtml(t.to_confirm)}</div></div></section>

      <section class="rsec"><div class="two">
        <div><h4>Checked and clear <span class="cnt">${clear.length}</span></h4><ul class="ok">${clear.map(([a, b]) => `<li>${icon("check")}<div><b>${esc(a)}</b><span>${esc(b)}</span></div></li>`).join("")}</ul></div>
        <div><h4>Still open <span class="cnt">${open.length}</span></h4><ul class="no">${open.map(([a, b]) => `<li>${icon("alert")}<div><b>${esc(a)}</b><span>${esc(b)}</span></div></li>`).join("")}</ul></div>
      </div></section>

      ${card(
        "plot",
        "Property identification",
        "Plot details and location",
        `<div class="two">
        ${kv([
          [
            "Survey number",
            esc(p.survey_no) + (p.subdiv ? "/" + esc(p.subdiv) : ""),
          ],
          ["Village", `${esc(p.village)} <small>LGD ${esc(p.lgd)}</small>`],
          ["Taluk", esc(p.taluk)],
          ["District", esc(p.district)],
          [
            "Revenue codes",
            p.rev_codes?.district
              ? `${esc(p.rev_codes.district)} / ${esc(p.rev_codes.taluk)} / ${esc(p.rev_codes.village)}`
              : "",
          ],
          [
            "Area (map)",
            `${fmt(p.area_sqm)} m² · ${fmt(sqft)} sq ft · ${acres.toFixed(2)} acre · ${(acres * 100).toFixed(1)} cents`,
          ],
          ["Centre point", esc(p.centroid.join(", "))],
          ["Neighbouring surveys", esc((p.neighbours || []).join(", ") || "–")],
        ])}
        <figure class="sk"><div id="rSketch">Drawing the plot…</div><figcaption>Plot and neighbouring surveys · TNGIS boundaries</figcaption></figure></div>
        <div class="m">Boundary and area are from the TNGIS digital cadastral map. They are an aid, not legal proof, and may differ from the recorded extent.</div>`,
        tag("TNGIS"),
      )}

      ${card("coin", "Encumbrance certificate analysis", ec ? `Survey ${ec.survey} · ${dmy(ec.from)} – ${dmy(ec.to)}` : "Registration Department", ecBody, ec ? (L?.open_loans ? tag("Open loan", "bad") : tag("Clear", "ok")) : tag("Not checked", "grey"))}
      ${card("road", "Road widening check", "National highways and acquisition notices", rwBody, rw ? (rw.status === "clear" ? tag("Clear", "ok") : rw.status === "corridor" ? tag("Corridor", "warn") : tag("Notified", "bad")) : tag("Not checked", "grey"))}
      ${card("doc", "Revenue records", "Patta / Chitta", pattaBody, f.patta ? tag("Read", "ok") : tag("Not checked", "grey"))}
      ${card("ruler", "Field measurement sketch", "FMB", fmbBody, f.fmb ? tag("Fetched", "ok") : tag("Not checked", "grey"))}

      <section class="rsec"><div class="sh"><div class="si">${icon("arrow")}</div><div class="st"><div class="eyebrow">Before you pay</div><h2>Recommended <em>next steps</em></h2></div></div>
        <div class="sc"><ol class="steps" id="rSteps">${t.next_steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ol></div></section>

      <div class="disc"><div class="wm">Plot<span class="slash">Choice</span></div>
        <p><b>Important.</b> This is an automated PlotChoice report built from government websites (TNGIS, tnreginet.gov.in, eservices.tn.gov.in) and public highway data at the time shown above.
        It is not a legal opinion. Checks marked “Not checked” were not done. Confirm every finding with the original records and a property advocate before paying.</p>
        <div class="m" id="rBy">Summary wording: rules (no AI).</div></div>
    </div>`;

    // The report is a complete page of its own. It is previewed in a modal (iframe) and can be
    // opened in a new window or printed to PDF from there.
    const docTitle = `PlotChoice – Land report – ${title}`;
    const css = await reportCss();
    const page = `<!doctype html><html lang="en"><head><meta charset="utf-8"><base href="${location.origin}/">
      <meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(docTitle)}</title>
      <style>${css}\nhtml,body{margin:0;background:#f5f3ee}#landReport{display:block}body.inModal #landReport .rbar{display:none}</style></head>
      <body class="reportOpen inModal"><div id="landReport" data-theme="${initialTheme()}">${html}</div>
      <script>(function(){var r=document.getElementById("landReport"),b=document.getElementById("rTheme");
        function set(t){r.dataset.theme=t;if(b){b.setAttribute("aria-pressed",t==="dark");b.setAttribute("aria-label",t==="dark"?"Switch to light theme":"Switch to dark theme");}}
        set(r.dataset.theme);if(b)b.onclick=function(){var t=r.dataset.theme==="dark"?"light":"dark";set(t);try{localStorage.setItem("ff-atlas-theme",t)}catch(e){}};})();<\/script></body></html>`;

    const m = modal();
    m.title.textContent = title;
    m.ai.className = "rm-ai";
    m.ai.innerHTML = `${icon("spark")} AI is writing the summary…`;
    m.el.style.display = "flex";
    document.body.classList.add("rmOpen");
    currentTitle = docTitle;
    const doc = await new Promise((res) => {
      m.frame.onload = () => res(m.frame.contentDocument);
      m.frame.srcdoc = page;
    });
    const $d = (id) => doc.getElementById(id);
    doc.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close();
    });

    sketch(p)
      .then((svg) => {
        if ($d("rSketch")) $d("rSketch").innerHTML = svg;
      })
      .catch(() => {
        if ($d("rSketch")) $d("rSketch").textContent = "";
      });

    // AI summary
    try {
      const r = await fetch("/api/docs/report/summary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ facts: factsForAI(p, f, sc) }),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok)
        throw new Error(
          typeof j.detail === "string" ? j.detail : `HTTP ${r.status}`,
        );
      if (!$d("rSum")) return;
      if (j.headline) $d("rHead").textContent = j.headline;
      if (j.summary) $d("rSum").textContent = j.summary;
      if (j.to_confirm?.length) {
        $d("rToc").innerHTML = tocHtml(j.to_confirm);
        $d("rTocN").textContent = j.to_confirm.length;
      }
      if (j.next_steps?.length)
        $d("rSteps").innerHTML = j.next_steps
          .map((x) => `<li>${esc(x)}</li>`)
          .join("");
      const by = `${icon("spark")} Summary written by ${esc(j.written_by)}`;
      $d("rAi").innerHTML = by;
      $d("rAi").className = "ai done";
      m.ai.innerHTML = by;
      m.ai.className = "rm-ai done";
      $d("rBy").textContent =
        `Summary wording: written by ${j.written_by} from the facts in this report (no owner names were sent). Scores and checks are computed by rules.`;
    } catch (e) {
      if (!$d("rAi")) return;
      const off = `${icon("spark")} AI summary unavailable – standard wording`;
      $d("rAi").innerHTML = off;
      $d("rAi").className = "ai off";
      $d("rAi").title = e.message;
      m.ai.innerHTML = off;
      m.ai.className = "rm-ai off";
      m.ai.title = e.message;
      $d("rBy").textContent =
        `Summary wording: rules (AI unavailable: ${e.message}).`;
    }
  }

  // ---------------- the preview modal ----------------
  let cssText = null,
    modalEls = null,
    currentTitle = "";
  async function reportCss() {
    if (cssText !== null) return cssText;
    try {
      cssText = await (await fetch("report.css")).text();
    } catch (e) {
      cssText = "";
    }
    return cssText;
  }

  function modal() {
    if (modalEls) return modalEls;
    const el = document.createElement("div");
    el.id = "rModal";
    el.innerHTML = `<div class="rm-box" role="dialog" aria-modal="true" aria-labelledby="rmTitle">
        <div class="rm-head">
          <div class="rm-t"><div class="rm-brand">Plot<span>Choice</span></div><div class="rm-sub"><span class="rm-eb">Land report</span> <span id="rmTitle"></span></div></div>
          <span class="rm-ai" id="rmAi"></span>
          <button type="button" class="rm-btn line" id="rmOpen">${icon("open")}Open in new window</button>
          <button type="button" class="rm-btn blue" id="rmPdf">${icon("down")}Download PDF</button>
          <button type="button" class="rm-x" id="rmClose" aria-label="Close">${icon("close")}</button>
        </div>
        <iframe id="rmFrame" title="Land report preview"></iframe>
      </div>`;
    document.body.appendChild(el);
    modalEls = {
      el,
      title: el.querySelector("#rmTitle"),
      ai: el.querySelector("#rmAi"),
      frame: el.querySelector("#rmFrame"),
    };
    el.addEventListener("click", (e) => {
      if (e.target === el) close();
    });
    el.querySelector("#rmClose").onclick = close;
    el.querySelector("#rmPdf").onclick = downloadPdf;
    el.querySelector("#rmOpen").onclick = openWindow;
    return modalEls;
  }

  function snapshot() {
    const d = modalEls?.frame.contentDocument;
    if (!d) return "";
    return (
      "<!doctype html>\n" +
      d.documentElement.outerHTML.replace(
        'class="reportOpen inModal"',
        'class="reportOpen"',
      )
    );
  }

  function openWindow() {
    const html = snapshot();
    if (!html) return;
    const w = window.open("", "_blank");
    if (!w) {
      alert(
        "The browser blocked the new window. Allow pop-ups for this page and try again.",
      );
      return;
    }
    w.document.open();
    w.document.write(html);
    w.document.close();
  }

  function downloadPdf() {
    const fw = modalEls?.frame.contentWindow;
    if (!fw) return;
    const old = document.title;
    document.title = currentTitle; // Chrome suggests this as the PDF file name
    fw.focus();
    fw.print();
    setTimeout(() => {
      document.title = old;
    }, 1000);
  }

  function tocHtml(items) {
    if (!items.length)
      return `<div class="m">Nothing specific to confirm from the records checked.</div>`;
    return items
      .map(
        (i) =>
          `<div class="toc"><div class="tt"><b>${esc(i.title)}</b>${tag("Record", "tint")}</div><p>${esc(i.detail)}</p>${i.source ? `<div class="src">Source: ${esc(i.source)}</div>` : ""}</div>`,
      )
      .join("");
  }

  function initialTheme() {
    try {
      const t = localStorage.getItem("ff-atlas-theme");
      if (t === "light" || t === "dark") return t;
    } catch (e) {
      /* storage off */
    }
    return window.matchMedia &&
      matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }

  function close() {
    if (modalEls) {
      modalEls.el.style.display = "none";
      modalEls.frame.srcdoc = "";
    }
    document.body.classList.remove("rmOpen");
  }

  function init(parcelGetter, factsGetter) {
    getParcel = parcelGetter;
    getFacts = factsGetter;
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && modalEls?.el.style.display === "flex") close();
    });
  }
  return { init, open, close, _score: score };
})();
