// Patta extract normalization: show only Patta No., Land type, Extent (Ares -> sq ft, sq m),
// and Owner name(s) in English with proper initials (e.g. ச -> S, சி -> C, க -> K).
import { fmtIN } from "../lib/format.js";

const SQM_PER_ARE = 100;
const SQFT_PER_SQM = 10.7639104;

const TAMIL_RE = /[\u0B80-\u0BFF]/;
const VOWELS = {
  அ: "a", ஆ: "aa", இ: "i", ஈ: "ee", உ: "u", ஊ: "oo",
  எ: "e", ஏ: "e", ஐ: "ai", ஒ: "o", ஓ: "o", ஔ: "au",
};
const CONSONANTS = {
  க: "k", ங: "ng", ச: "s", ஞ: "nj", ட: "d", ண: "n", த: "th", ந: "n",
  ப: "p", ம: "m", ய: "y", ர: "r", ல: "l", வ: "v", ழ: "zh", ள: "l",
  ற: "r", ன: "n", ஜ: "j", ஷ: "sh", ஸ: "s", ஹ: "h",
};
const SIGNS = {
  "ா": "a", "ி": "i", "ீ": "ee", "ு": "u", "ூ": "oo",
  "ெ": "e", "ே": "e", "ை": "ai", "ொ": "o", "ோ": "o", "ௌ": "au",
};
const VIRAMA = "்";

// Initial single-letter mapping for Tamil initials (e.g. ச -> S, சி/சீ -> C, க/கா/கி -> K)
const INITIAL_MAP = {
  அ: "A", ஆ: "A", இ: "I", ஈ: "E", உ: "U", ஊ: "U", எ: "E", ஏ: "E", ஐ: "I", ஒ: "O", ஓ: "O", ஔ: "A",
  க: "K", ங: "N", ச: "S", ஞ: "G", ட: "D", ண: "N", த: "T", ந: "N",
  ப: "P", ம: "M", ய: "Y", ர: "R", ல: "L", வ: "V", ழ: "Z", ள: "L",
  ற: "R", ன: "N", ஜ: "J", ஷ: "S", ஸ: "S", ஹ: "H",
};

function tamilInitialLetter(syllable) {
  const ch = syllable[0];
  const sign = syllable[1] || "";
  if (ch === "ச" && (sign === "ி" || sign === "ீ")) return "C"; // சி / சீ -> C
  return INITIAL_MAP[ch] || "";
}

function transliterateWord(word) {
  if (!TAMIL_RE.test(word)) return word;
  // Single Tamil syllable (consonant + optional vowel sign, or single vowel) acts as an initial
  const initMatch = word.match(/^([\u0B85-\u0BB9][\u0BBE-\u0BCD]?)$/);
  if (initMatch) {
    const letter = tamilInitialLetter(initMatch[1]);
    if (letter) return letter;
  }
  const out = [];
  for (let i = 0; i < word.length; ) {
    const ch = word[i];
    if (CONSONANTS[ch]) {
      let base = CONSONANTS[ch];
      if (ch === "ச" && word[i - 1] === VIRAMA && word[i - 2] === "ச") base = "ch";
      else if (ch === "ர" && word[i - 1] === VIRAMA && word[i - 2] === "ற") base = "tr";
      const nxt = word[i + 1] || "";
      if (nxt === VIRAMA) {
        out.push(base);
        i += 2;
        continue;
      }
      if (SIGNS[nxt]) {
        out.push(base + SIGNS[nxt]);
        i += 2;
        continue;
      }
      out.push(base + "a");
      i += 1;
      continue;
    }
    if (VOWELS[ch]) out.push(VOWELS[ch]);
    else if (ch === "ஃ") out.push("h");
    else if (!SIGNS[ch] && ch !== VIRAMA) out.push(ch);
    i += 1;
  }
  const joined = out.join("").replace(/aa$/i, "a");
  return joined ? joined[0].toUpperCase() + joined.slice(1) : "";
}

/**
 * Convert Tamil or mixed owner text into clean English with proper uppercase initials
 * (e.g. "ச. குமார்" -> "S. Kumar", "சி. ராமசாமி" -> "C. Ramasamy", "க. செல்வம்" -> "K. Selvam").
 */
export function tamilToEnglishName(raw) {
  const txt = String(raw ?? "").trim();
  if (!txt) return "";
  // Normalize relation markers and whitespace around dots
  let s = txt
    .replace(/த\/பெ|ம\/பெ|க\/பெ/g, (m) => (m === "த/பெ" ? "S/o" : m === "ம/பெ" ? "D/o" : "W/o"))
    .replace(/\s*\.\s*/g, ". ")
    .replace(/\s+/g, " ")
    .trim();
  // Separate adjacent dots cleanly: "சி.ரா. குமார்" -> "C. R. Kumar"
  s = s.replace(/([^\s.]+)\./g, (_, tok) => {
    const t = tok.trim();
    if (/^[A-Za-z]$/.test(t)) return `${t.toUpperCase()}.`;
    if (TAMIL_RE.test(t)) {
      const m = t.match(/^([\u0B85-\u0BB9][\u0BBE-\u0BCD]?)$/);
      if (m) return `${tamilInitialLetter(m[1]) || transliterateWord(t)[0] || ""}.`;
      return `${transliterateWord(t)}.`;
    }
    return `${t}.`;
  });
  return s
    .split(" ")
    .map((part) => {
      if (!part) return "";
      if (/^[A-Za-z]\.$/.test(part)) return part.toUpperCase();
      if (/^[sdwhc]\/o$/i.test(part)) return part[0].toUpperCase() + "/o";
      if (TAMIL_RE.test(part)) return transliterateWord(part);
      return part;
    })
    .filter(Boolean)
    .join(" ");
}

/** Parse extent text ("0 - 12.50", "0.12.50", "12.5 Ares", "12.5") into { ares, sqm, sqft, label }. */
export function formatExtentAres(raw) {
  const t = String(raw ?? "").trim();
  if (!t) return null;
  let ares = null;
  let sqm = null;
  // Hect - Are (e.g. "0 - 12.50" or "0.12.50")
  let m = t.match(/^(\d{1,3})\s*[-.]\s*(\d{1,2}(?:\.\d{1,2})?)\s*(?:hect(?:ares?)?|ha)?\.?$/i);
  if (m) {
    ares = Number(m[1]) * 100 + Number(m[2]);
  } else if ((m = t.match(/^(\d{1,3})\.(\d{2})\.(\d{2})\s*(?:hect(?:ares?)?|ha)?\.?$/i))) {
    sqm = Number(m[1]) * 10000 + Number(m[2]) * 100 + Number(m[3]);
    ares = sqm / SQM_PER_ARE;
  } else if ((m = t.match(/^(\d+(?:\.\d+)?)\s*(?:ha|hect(?:ares?)?)\b/i))) {
    ares = Number(m[1]) * 100;
  } else if ((m = t.match(/^(\d+(?:\.\d+)?)\s*(?:sq\.?\s*m|sqm|m2|m²)\b/i))) {
    sqm = Number(m[1]);
    ares = sqm / SQM_PER_ARE;
  } else if ((m = t.match(/^(\d+(?:\.\d+)?)\s*(?:ares?|are|a)?\.?$/i))) {
    ares = Number(m[1]);
  }
  if (ares === null || !Number.isFinite(ares)) return null;
  if (sqm === null) sqm = ares * SQM_PER_ARE;
  const sqft = sqm * SQFT_PER_SQM;
  const areStr = Number.isInteger(ares) ? String(ares) : ares.toFixed(2).replace(/\.?0+$/, "");
  return {
    ares,
    sqm,
    sqft,
    label: `${areStr} Ares (${fmtIN(Math.round(sqft))} sq ft · ${fmtIN(Math.round(sqm * 100) / 100)} sq m)`,
  };
}

const LAND_WORD_LIST = [
  [/nanjai|nansai|நஞ்சை|நன்செய்|\bwet\b/i, "Nanjai (Wet)"],
  [/manavari|மானாவாரி/i, "Manavari"],
  [/punjai|punsai|புஞ்சை|புன்செய்|\bdry\b/i, "Punjai (Dry)"],
  [/natham|நத்தம்/i, "Grama Natham"],
  [/poramboke|புறம்போக்கு/i, "Government (Poramboke)"],
  [/ryotwari|ரயத்வாரி/i, "Ryotwari (Private)"],
];

export function formatLandTypeValue(raw) {
  const s = String(raw ?? "").trim();
  if (!s) return "";
  for (const [re, label] of LAND_WORD_LIST) {
    if (re.test(s)) return label;
  }
  return TAMIL_RE.test(s) ? tamilToEnglishName(s) : s;
}

const kvLookup = (pairs, re) => {
  for (const [k, v] of pairs) {
    if (re.test(String(k || "")) && String(v ?? "").trim()) return String(v).trim();
  }
  return "";
};

const tableColumnValues = (table, headerRe) => {
  if (!Array.isArray(table) || table.length < 2) return [];
  const head = Array.isArray(table[0]) ? table[0] : null;
  if (!head) return [];
  const idx = head.findIndex((c) => headerRe.test(String(c || "")));
  if (idx < 0) return [];
  return table
    .slice(1)
    .map((r) => (Array.isArray(r) ? String(r[idx] ?? "").trim() : ""))
    .filter(Boolean);
};

/**
 * Extract ONLY the 4 required Patta fields: Patta NO, Land type, Ext Ares -> sq feet & sq m,
 * and Owner name in English (with initials). Returns [] if no recognizable Patta data is present.
 */
export function extractPattaFields({ info = {}, fields = {}, rows = [], owners = [], landDetailsRows = [] } = {}) {
  const pairs = [
    ...Object.entries(fields || {}),
    ...(landDetailsRows || []).filter((r) => Array.isArray(r) && r.length === 2),
    ...(rows || []).filter((r) => Array.isArray(r) && r.length === 2),
  ];

  const pattaNo =
    kvLookup(pairs, /patta\s*(?:no|number)|பட்டா\s*எண்/i) ||
    tableColumnValues(owners, /patta\s*(?:no|number)|பட்டா/i)[0] ||
    tableColumnValues(rows, /patta\s*(?:no|number)|பட்டா/i)[0] ||
    tableColumnValues(landDetailsRows, /patta\s*(?:no|number)|பட்டா/i)[0] ||
    String(info.patta_no || "").trim();

  const rawLand =
    kvLookup(pairs, /land\s*type|classif|வகைபாடு|நில\s*வகை/i) ||
    tableColumnValues(landDetailsRows, /land\s*type|classif|வகை/i)[0] ||
    tableColumnValues(rows, /land\s*type|classif|வகை/i)[0] ||
    "";
  const landType = formatLandTypeValue(rawLand);

  const rawExt =
    kvLookup(pairs, /extent|area|hect|are\b|விஸ்தீரணம்/i) ||
    tableColumnValues(landDetailsRows, /extent|area|hect|are\b|விஸ்தீரணம்/i)[0] ||
    tableColumnValues(rows, /extent|area|hect|are\b|விஸ்தீரணம்/i)[0] ||
    "";
  const extObj = formatExtentAres(rawExt);
  const extentVal = extObj ? extObj.label : rawExt;

  // Owner names from owners table, Owner field, or structured rows
  const rawOwners = [
    ...tableColumnValues(owners, /owner|name|உரிமையாளர்|பெயர்/i),
    ...tableColumnValues(rows, /owner|உரிமையாளர்|பெயர்/i),
  ];
  if (!rawOwners.length) {
    const ownerField = kvLookup(pairs, /^owner|owner\s*\(s\)|உரிமையாளர்/i);
    if (ownerField) rawOwners.push(...ownerField.split(/[;\n]/).map((x) => x.trim()).filter(Boolean));
  }
  const cleanOwners = Array.from(
    new Set(
      rawOwners
        .map((n) => n.replace(/^\s*\d+\s*[.)]?\s*/, "").trim())
        .filter((n) => n && !/^[\d\s./-]+$/.test(n))
        .map(tamilToEnglishName),
    ),
  );
  const ownerVal = cleanOwners.join("; ");

  const hasStructured = !!(pattaNo || landType || extentVal);
  if (!hasStructured && !ownerVal) return [];

  const out = [];
  if (pattaNo) out.push(["Patta No.", pattaNo]);
  if (landType) out.push(["Land type", landType]);
  if (extentVal) out.push(["Extent", extentVal]);
  if (ownerVal) out.push(["Owner name (English)", ownerVal]);
  return hasStructured ? out : [];
}

/** Extract highlighted Land Type summary for A-Register / Land Type views. */
export function extractLandTypeLabel({ land = {}, fields = {}, rows = [], landDetailsRows = [] } = {}) {
  const pairs = [
    ...Object.entries(fields || {}),
    ...(landDetailsRows || []).filter((r) => Array.isArray(r) && r.length === 2),
    ...(rows || []).filter((r) => Array.isArray(r) && r.length === 2),
  ];
  const raw =
    kvLookup(pairs, /land\s*type|classif|வகைபாடு|நில\s*வகை/i) ||
    tableColumnValues(landDetailsRows, /land\s*type|classif|வகை/i)[0] ||
    tableColumnValues(rows, /land\s*type|classif|வகை/i)[0] ||
    (land.labels || []).join(", ");
  return formatLandTypeValue(raw);
}
