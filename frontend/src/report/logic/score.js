import { ownership } from "./ownership.js";
import { restrictedLabels } from "./restrictedLabels.js";
import { years } from "./years.js";
import { hardStops } from "./hardStops.js";
import { THRESHOLDS, LEVEL_RANK } from "./scoreConfig.js";

export function score(p, f) {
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
  const P = p.power;
  if (P?.status === "crosses" && r < 25) {
    r = 25;
    rNote = (rNote === "clear" ? "" : rNote + "; ") + "HT power line over the plot";
  } else if (P?.status === "corridor" && r < 18) {
    r = 18;
    rNote = (rNote === "clear" ? "" : rNote + "; ") + "inside HT line corridor";
  }
  cats.push({ name: "Road widening / HT line", pts: r, max: 30, note: rNote });

  {
    const o = ownership(f),
      A = f.areg?.land;
    let pts = o.match === false ? 15 : f.patta ? 0 : 10;
    let note =
      o.match === false
        ? "owner differs from EC"
        : o.match
          ? "owner matches EC"
          : f.patta
            ? "patta read"
            : "patta not fetched";
    if (A?.verdict === "restricted") {
      pts = 20;
      note = "A-Register: " + restrictedLabels(A).join(", ").toLowerCase();
    } // temple / water body / poramboke
    const W = p.water;
    // The map is a warning; the A-Register / TSLR is the government record and wins.
    const big = W?.status === "inside" && W.inside.some((x) => x.pct >= 10);
    if (big && A?.verdict !== "private" && pts < 20) {
      pts = 20;
      note = "plot overlaps a water body on the map";
    } else if (W?.status === "inside" && pts < 8) {
      pts = 8;
      note +=
        A?.verdict === "private"
          ? "; map shows a water body overlap but the A-Register says private – check"
          : "; small water body overlap on the map – check";
    } else if (W?.status === "near" && pts < 8) {
      pts = 8;
      note += `; within ${W.near_m} m of a water body`;
    }
    const Q = f.waqf;
    if (Q?.status === "waqf" && pts < 20) {
      pts = 20;
      note = "listed in the Waqf Board lands list";
    } else if (Q?.status === "check" && pts < 8) {
      pts = 8;
      note += "; possible Waqf land entry – check";
    }
    const B = p.burial;
    if (
      B?.status === "inside" &&
      B.inside.some((x) => x.pct >= 10) &&
      A?.verdict !== "private" &&
      pts < 20
    ) {
      pts = 20;
      note = "plot overlaps a burial ground on the map";
    } else if (B?.status === "inside" && pts < 8) {
      pts = 8;
      note += "; burial ground overlap on the map – check";
    }
    cats.push({ name: "Title / Patta", pts, max: 20, note });
  }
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

  // Which record each line comes from, and whether its check was actually done.
  const META = {
    Encumbrance: ["Encumbrance certificate", !!(ec && L)],
    "Road widening / HT line": ["TNGIS map + NH / HT line layers", !!rw],
    "Title / Patta": ["Patta / A-Register / Waqf list / map layers", !!f.patta],
    "Boundary / FMB": ["FMB sketch", !!f.fmb],
    "EC coverage": ["Encumbrance certificate", !!ec],
  };
  cats.forEach((c) => {
    [c.src, c.done] = META[c.name];
  });

  const total = cats.reduce((a, c) => a + c.pts, 0);
  const baseLevel = total >= THRESHOLDS.high ? "HIGH" : total >= THRESHOLDS.medium ? "MEDIUM" : "LOW";
  const stops = hardStops(p, f);
  const level = stops.reduce((lv, s) => (LEVEL_RANK[s.floor] > LEVEL_RANK[lv] ? s.floor : lv), baseLevel);
  const checksDone = cats.filter((c) => c.done).length;
  return {
    cats,
    total,
    level,
    baseLevel,
    hardStops: stops,
    checksDone,
    checksTotal: cats.length,
    incomplete: checksDone < cats.length,
  };
}
