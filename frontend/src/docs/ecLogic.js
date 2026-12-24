// Pure logic of the EC dialog: period maths, SRO match ranking, hierarchy auto-pick, the facts it saves and the
// loan table rows.
import { aiLabel, bestByName, keySim, pick } from "../lib/names.js";

/** how far back the default EC period starts (1 Jan of this year minus N) */
export const EC_YEARS_BACK = 13;

const s = (x) => String(x ?? "");

/** local-date "YYYY-MM-DD" */
export const isoDate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** 1 Jan N years before `today` as YYYY-MM-DD */
export const yearsBackStart = (years, today = new Date()) =>
  isoDate(new Date(today.getFullYear() - years, 0, 1));

/** default period: 1 Jan EC_YEARS_BACK years ago .. yesterday */
export function defaultPeriod(today = new Date()) {
  return { from: yearsBackStart(EC_YEARS_BACK, today), to: isoDate(new Date(today.getTime() - 864e5)) };
}

/** "Set the last 13 years" (shorter search when TNREGINET has more than 200 entries) */
export function lastYearsFrom(years = 13, now = new Date()) {
  const d = new Date(now.getTime());
  d.setFullYear(d.getFullYear() - years);
  return isoDate(d);
}

/**
 * /ec/find-village matches -> {found, alts}. Only matches in the plot's district; best score first, and
 * the SRO whose code ends ":1" wins ties. `found` only when it is a (near) exact name match; up to 4 others
 * are offered as alternatives.
 */
export function rankMatches(matches) {
  const ms = (matches || [])
    .filter((m) => m.in_hint_district)
    .sort(
      (a, b) =>
        b.score - a.score || (b.sro_code.endsWith(":1") ? 1 : 0) - (a.sro_code.endsWith(":1") ? 1 : 0),
    );
  const found = ms.length && ms[0].score >= 0.95 ? ms[0] : null;
  return { found, alts: ms.filter((m) => m !== found).slice(0, 4) };
}

// Phonetic key for TNREGINET Zone/District/SRO/Village names (handles Tiruchirappalli~Trichy, zh~l, th~t, oo~u, nb~mb).
export const ecKey = (x) =>
  String(x || "")
    .toLowerCase()
    .replace(/\(.*?\)/g, "")
    .replace(/zh/g, "l")
    .replace(/oo/g, "u")
    .replace(/ee/g, "i")
    .replace(/aa/g, "a")
    .replace(/th/g, "t")
    .replace(/dh/g, "d")
    .replace(/sh/g, "s")
    .replace(/[^a-z]/g, "")
    .replace(/y/g, "i")
    .replace(/(.)\1+/g, "$1")
    .replace(/nb/g, "mb")
    .replace(/np/g, "mp")
    .replace(/(.)\1+/g, "$1");

const ecPhKey = (x) =>
  ecKey(x)
    .replace(/ch/g, "s")
    .replace(/g/g, "k")
    .replace(/b/g, "p")
    .replace(/d/g, "t")
    .replace(/c/g, "s")
    .replace(/(.)\1+/g, "$1");

const ecAeKey = (x) => ecPhKey(x).replace(/e/g, "a").replace(/(.)\1+/g, "$1");

/** Pick village by code or name, falling back to Tamil transliteration & phonetic matching (`Tennanbadi` ~ `Thennambadi`, `Gathelrev` ~ `Kethalrev`). */
export function ecPick(list, code, name) {
  const direct = pick(list, code, name);
  if (direct || !name) return direct;
  const q = ecKey(name),
    pq = ecPhKey(name),
    aeq = ecAeKey(name);
  if (!q) return null;
  let top = null,
    score = 0;
  list.forEach((o) => {
    let sc = keySim(ecKey(o.label), q);
    const po = ecPhKey(o.label);
    if (pq && po === pq) sc = Math.max(sc, 0.99);
    else if (aeq && pq.length >= 6 && ecAeKey(o.label) === aeq && Math.abs(po.length - pq.length) <= 1) sc = Math.max(sc, 0.96);
    else if (pq) sc = Math.max(sc, keySim(po, pq) * 0.95);
    if (sc > score) {
      score = sc;
      top = o;
    }
  });
  return score >= 0.8 ? top : null;
}

const sroBaseKey = (label) =>
  ecKey(
    String(label || "")
      .replace(/\(.*?\)/g, "")
      .split(/[_-]/)[0]
      .replace(/\bjoint\s*(?:i+|1|2|3)\b/gi, ""),
  );

const isActiveSro = (o) => !String(o.value || "").endsWith(":0") && !/closed/i.test(o.label || "");

const ZONE_BY_DIST = {
  ariyalur: "trichi",
  arialur: "trichi",
  chengalpatu: "chengalpatu",
  chenai: "chenai",
  coimbatore: "coimbatore",
  cudalore: "cudalore",
  darmapuri: "salem",
  dindigul: "madurai",
  erode: "coimbatore",
  kalakurichi: "cudalore",
  kanchipuram: "chengalpatu",
  kaniakumari: "tirunelveli",
  karur: "trichi",
  krisnagiri: "salem",
  madurai: "madurai",
  maialaduturai: "tanjore",
  mailaduturai: "tanjore",
  nagapatinam: "tanjore",
  namakal: "salem",
  perambalur: "trichi",
  pudukotai: "trichi",
  ramanatapuram: "ramanatapuram",
  ranipet: "velore",
  salem: "salem",
  sivaganga: "ramanatapuram",
  tenkasi: "tirunelveli",
  tanjavur: "tanjore",
  tenilgiris: "coimbatore",
  teni: "madurai",
  tiruvalur: "chenai",
  tiruvarur: "tanjore",
  tiruchirapali: "trichi",
  tirunelveli: "tirunelveli",
  tirupatur: "velore",
  tirupur: "coimbatore",
  tiruvanamali: "velore",
  tiruvanamalai: "velore",
  totukudi: "tirunelveli",
  tuticorin: "tirunelveli",
  velore: "velore",
  vilupuram: "cudalore",
  virudunagar: "ramanatapuram",
};

const DIST_ALIASES = {
  dindigul: ["dindugul", "palani"],
  kanchipuram: ["kanchipuram", "kancepuram", "chengalpatu"],
  sivaganga: ["sivagengai", "karaikudi"],
  tenilgiris: ["uti", "oti"],
  teni: ["periakulam"],
  tiruchirapali: ["trichi", "arialur"],
  tirupur: ["tirupur"],
  mailaduturai: ["maialaduturai", "maiyaladuturai"],
  kaniakumari: ["kaniakumari", "martandam"],
  madurai: ["madurainort", "maduraisout"],
  coimbatore: ["coimbatorenort", "coimbatoresout"],
  salem: ["salemeast", "salemwest"],
  chengalpatu: ["chengalpatu", "tambaram"],
  chenai: ["chenaicentral", "chenainort", "chenaisout"],
  tanjavur: ["tanjavur", "kumbakonam", "patukotai", "tiruvarur"],
  tirunelveli: ["tirunelveli", "cheranmahadevi", "palaiankotai"],
  tenkasi: ["tenkasi", "tirunelveli", "cheranmahadevi", "palaiankotai"],
  kalakurichi: ["kalakurichi", "vilupuram", "cudalore"],
  cudalore: ["cudalore", "chidambaram", "virutachalam"],
  vilupuram: ["vilupuram", "tindivanam"],
};

const bestAliasScore = (distLabel, aliases) => {
  const dk = ecKey(distLabel);
  return Math.max(0, ...aliases.map((a) => keySim(dk, a)));
};

/** no exact SRO match: map revenue district -> TNREGINET zone/districts and search active SROs by taluk/village */
export function guessHierarchy(H, p) {
  const dk = ecKey(p.district),
    tk = ecKey(p.taluk),
    vk = ecKey(p.village);
  const aliases = [dk, ...(DIST_ALIASES[dk] || [])].filter(Boolean);
  const zoneHint = ZONE_BY_DIST[dk] || (dk.length >= 3 ? dk : "");
  const matchedZone = zoneHint
    ? H.find((z) => keySim(ecKey(z.label), zoneHint) >= 0.72) || bestByName(H, zoneHint)
    : null;
  const zones = matchedZone ? [matchedZone] : H;

  // Search all active SROs in the zone (e.g. Thuraiyur taluk in Tiruchirappalli sits under Ariyalur Reg. District).
  let best = null,
    bestScore = 0;
  for (const z of zones) {
    for (const d of z.children || []) {
      const dScore = aliases.length ? bestAliasScore(d.label, aliases) : 0;
      for (const sr of (d.children || []).filter(isActiveSro)) {
        const sKey = ecKey(sr.label),
          bKey = sroBaseKey(sr.label);
        const tScore = tk ? Math.max(keySim(sKey, tk), keySim(bKey, tk)) : 0;
        const vScore = vk && vk.length >= 4 ? Math.max(keySim(sKey, vk), keySim(bKey, vk)) * 0.92 : 0;
        const hit = Math.max(tScore, vScore);
        if (hit < 0.75) continue;
        const joint = /\bjoint\s*(?:1|i)\b/i.test(sr.label) ? 0.02 : 0;
        const total = hit + 0.12 * dScore + joint;
        if (total > bestScore) {
          bestScore = total;
          best = { zone: z, dist: d, sro: sr };
        }
      }
    }
  }
  if (best) return best;

  let zone = null,
    dist = null,
    distScore = 0;
  for (const z of zones) {
    for (const d of z.children || []) {
      const sc = aliases.length ? bestAliasScore(d.label, aliases) : 0;
      if (sc > distScore) {
        distScore = sc;
        zone = z;
        dist = d;
      }
    }
  }
  if (distScore < 0.72) return { zone: ZONE_BY_DIST[dk] && matchedZone ? matchedZone : null, dist: null, sro: null };
  const sro = bestByName((dist?.children || []).filter(isActiveSro), p.taluk);
  return { zone, dist, sro };
}

/** resolve zone/district/SRO objects from fetcher codes (the village->SRO lookup) */
export function resolveCodes(H, m) {
  const z = H.find((o) => o.value === m.zone_code);
  const d = (z?.children || []).find((o) => o.value === m.district_code);
  const sr = (d?.children || []).find((o) => o.value === m.sro_code);
  return { z, d, s: sr };
}

/** the request body of /api/docs/ec/start-search */
export function startBody({ z, d, s: sro, v, from, to, survey, subdiv, includeParents, others = [] }) {
  const body = {
    search_mode: "survey",
    zone: z.label,
    district: d.label,
    sro: sro.label,
    village: v.label,
    zone_code: z.value,
    district_code: d.value,
    sro_code: sro.value,
    village_code: v.value,
    ec_start_date: from,
    ec_end_date: to,
    survey_no: s(survey).trim(),
    sub_division: s(subdiv).trim(),
  };
  if (includeParents === false) body.include_parent_surveys = false;
  if (others.length) body.extra_surveys = others.map((o) => ({ survey_no: s(o.survey).trim(), sub_division: s(o.subdiv).trim() }));
  return body;
}

/** "148/1" from a survey number and sub-division, as TNREGINET's search rows name it */
export const rowLabel = (survey, subdiv) => {
  const sv = s(survey).trim(),
    sd = s(subdiv).trim();
  return sd ? `${sv}/${sd}` : sv;
};

/**
 * A joint EC (one search for several surveys of the block): the facts.ec of each survey the portal searched.
 * `main` is this dialog's survey and its fact; `others` are [{p, survey, subdiv}]; `searched` the labels the portal
 * added (joint_surveys). Every fact names all the surveys of the search and one joint_id, so the report shows the
 * EC once for them.
 */
export function jointEcFacts({ main, others, searched, sid }) {
  const hit = new Set(searched.map((x) => s(x).toUpperCase()));
  const used = others.filter((o) => hit.has(rowLabel(o.survey, o.subdiv).toUpperCase()));
  const joint = [rowLabel(main.ec.survey, main.ec.subdiv), ...used.map((o) => rowLabel(o.survey, o.subdiv))];
  if (joint.length < 2) return { main: main.ec, others: [] };
  const tag = { joint, joint_id: sid };
  return {
    main: { ...main.ec, ...tag },
    others: used.map((o) => ({ p: o.p, ec: { ...main.ec, survey: s(o.survey).trim(), subdiv: s(o.subdiv).trim(), ...tag } })),
  };
}

/** facts.ec of a finished search */
export function ecFact({ r, z, d, s: sro, v, from, to, survey, subdiv, now = new Date() }) {
  return {
    when: now.toISOString(),
    nil: !!r.nil,
    pdf: !!r.pdf,
    download_url: r.download_url || "",
    message: r.message || "",
    zone: z?.label || "",
    reg_district: d?.label || "",
    sro: sro?.label || "",
    reg_village: v?.label || "",
    from,
    to,
    survey: s(survey).trim(),
    subdiv: s(subdiv).trim(),
  };
}

/** facts.loans of a nil EC (nothing registered, so nothing to check) */
export const nilLoans = () => ({
  verdict: "No documents registered in the EC period.",
  open_loans: 0,
  loans: [],
  entries: [],
  method: "nil EC",
  unmatched_closers: [],
});

/** "EC_<village>_S<survey>.pdf" */
export const ecFileName = (villageText, survey) =>
  `EC_${(villageText || "village").replace(/\W+/g, "_")}_S${s(survey).replace(/\W+/g, "-")}.pdf`;

/** the loan check URL belonging to an EC download URL */
export const loansUrl = (downloadUrl) => downloadUrl.replace("/download/", "/loans/");

const hasTamil = (t) => /[\u0B80-\u0BFF]/.test(t || "");

const parseDocYear = (docNo) => {
  const m = String(docNo || "").match(/(\d+)\s*\/\s*((?:19|20)\d{2})/);
  return m ? Number(m[2]) * 1000000 + Number(m[1]) : 0;
};

/** one row of the loan table */
export function loanRow(e) {
  const claimant = s(e.claimant),
    claimantEn = s(e.claimant_en) || claimant,
    executant = s(e.executant),
    executantEn = s(e.executant_en) || executant;
  return {
    docNo: s(e.doc_no),
    date: s(e.date),
    nature: s(e.nature),
    claimant: claimantEn,
    claimantTa: hasTamil(claimant) && claimantEn !== claimant ? claimant : "",
    executant: executantEn,
    executantTa: hasTamil(executant) && executantEn !== executant ? executant : "",
    amount: e.amount ? "₹" + s(e.amount) : "",
    cls: s(e.status),
    status: e.status === "open" ? "OPEN" : e.status === "closed" ? closedText(e.closed_by) : "",
  };
}

const closedText = (by) => (by?.length ? "closed by " + by.join(", ") : "closed");

const TRANSFER_RE = /\b(sale|settlement|gift|partition|exchange|will|release\s*deed|conveyance)\b/i;

/** everything the loan box shows, from the /loans/ response */
export function loanView(r) {
  const open = r.open_loans || 0,
    loans = r.loans || [],
    all = r.entries || [];
  const rows = loans.map(loanRow).sort((a, b) => parseDocYear(b.docNo) - parseDocYear(a.docNo));
  const openLoans = rows.filter((x) => x.cls === "open");
  const closedLoans = rows.filter((x) => x.cls !== "open");
  const transfers = all.filter((e) => e.kind !== "loan" && e.kind !== "loan closed" && TRANSFER_RE.test(e.nature || ""));
  const lastTransfer = [...transfers].reverse().find((e) => e.claimant_en || e.claimant || e.executant_en || e.executant);
  const latestOwner = lastTransfer
    ? {
        docNo: s(lastTransfer.doc_no),
        date: s(lastTransfer.date),
        nature: s(lastTransfer.nature),
        nameEn: s(lastTransfer.claimant_en) || s(lastTransfer.claimant),
        nameTa:
          hasTamil(lastTransfer.claimant) && (s(lastTransfer.claimant_en) || "") !== s(lastTransfer.claimant)
            ? s(lastTransfer.claimant)
            : "",
        fromEn: s(lastTransfer.executant_en) || s(lastTransfer.executant),
      }
    : null;
  return {
    open,
    cls: open ? "bad" : "good",
    verdict: s(r.verdict),
    method: aiLabel(r.method),
    note: r.note ? s(r.note) : "",
    loans: rows,
    openLoans,
    closedLoans,
    openCount: openLoans.length,
    closedCount: closedLoans.length,
    totalDocs: all.length,
    latestOwner,
    unmatched: r.unmatched_closers?.length ? r.unmatched_closers.map(s).join(", ") : "",
    all: all.map((e) => {
      const exec = s(e.executant),
        execEn = s(e.executant_en) || exec,
        claim = s(e.claimant),
        claimEn = s(e.claimant_en) || claim;
      return {
        docNo: s(e.doc_no),
        date: s(e.date),
        nature: s(e.nature),
        kind: s(e.kind),
        executant: execEn,
        executantTa: hasTamil(exec) && execEn !== exec ? exec : "",
        claimant: claimEn,
        claimantTa: hasTamil(claim) && claimEn !== claim ? claim : "",
        amount: e.amount ? "₹" + s(e.amount) : "",
      };
    }),
  };
}

/** the /ec/other-offices query for the zone / district / SRO / village picked in the dialog */
export const otherOfficesQuery = ({ z, d, s: sro, v }) =>
  `zone_code=${encodeURIComponent(z.value)}&district_code=${encodeURIComponent(d.value)}` +
  `&sro_code=${encodeURIComponent(sro.value)}&village_code=${encodeURIComponent(v.value)}&village=${encodeURIComponent(v.label)}`;

/** {z, d, s, v} option objects of an office found by /ec/other-offices, as startBody wants them */
export const officeChoice = (o) => ({
  z: { label: o.zone, value: o.zone_code },
  d: { label: o.district, value: o.district_code },
  s: { label: o.sro, value: o.sro_code },
  v: { label: o.village, value: o.village_code },
});

/** one office of facts.ec_offices: "open" until its EC is searched (no session ids: they are only good while the
 * fetcher keeps the PDF) */
export const officeFact = (o) => ({
  sro: o.sro,
  district: o.district,
  village: o.village,
  closed: !!o.closed,
  status: o.status === "searched" || o.status === "nil" ? o.status : "open",
  ...(o.download_url ? { download_url: o.download_url } : {}),
  ...(o.from ? { from: o.from, to: o.to } : {}),
});

/** the parts of /ec/loans-joined: the main EC (when it was a PDF) and every other office searched with a PDF */
export const joinedParts = (main, offices) => [
  ...(main.pdf ? [{ session_id: main.sid, office: main.ec.sro }] : []),
  ...offices.filter((o) => o.status === "searched" && o.sid).map((o) => ({ session_id: o.sid, office: o.sro })),
];
