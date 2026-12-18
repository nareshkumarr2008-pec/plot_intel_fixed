// Building value for registration: plinth area x construction rate (with optional regional uplift),
// less depreciation for age (pure, no React).
//
// The official PWD plinth-area rates (per sq m, by type of construction, revised from 16.08.2025) and the
// depreciation table are applied by the Registration Department using diminishing (compound) depreciation
// capped at 60 years of age. The rate and yearly depreciation are entered by the person from the TNREGINET
// building value calculator or the Sub-Registrar, and this tool shows the arithmetic.

import { AREA_UNITS, convert } from "./units.js";

export const PWD_MAX_AGE_YEARS = 60;

export const REGIONAL_UPLIFTS = [
  { id: "none", label: "Already included in rate (0%)", pct: 0 },
  { id: "chennai", label: "Chennai Corp & 32 km belt (+20%)", pct: 20 },
  { id: "coimbatore", label: "Coimbatore / Erode / Tiruppur Corp (+15%)", pct: 15 },
  { id: "corp", label: "Other Corporations & hill stations (+10%)", pct: 10 },
  { id: "municipality", label: "Municipalities (+5%)", pct: 5 },
];

/**
 * Compute depreciated building value.
 * @param {{area:number, areaUnit?:string, rate:number, rateUnit?:string, age?:number, deprPerYear?:number, maxDepr?:number, maxAge?:number, deprMethod?:string, regionPct?:number}} p
 *   rate is rupees per rateUnit (sqft or sqm); deprPerYear, maxDepr, and regionPct are percentages
 */
export function buildingValue({
  area,
  areaUnit = "sqft",
  rate,
  rateUnit = "sqft",
  age = 0,
  deprPerYear = 0,
  maxDepr = 100,
  maxAge = PWD_MAX_AGE_YEARS,
  deprMethod = "compound",
  regionPct = 0,
}) {
  const areaInRateUnit = convert(area || 0, areaUnit, rateUnit, AREA_UNITS);
  const effectiveRate = (rate || 0) * (1 + Math.max(0, regionPct || 0) / 100);
  const newCost = areaInRateUnit * effectiveRate;
  const rawAge = Math.max(0, age || 0);
  const ageCapped = maxAge > 0 && rawAge > maxAge;
  const effectiveAge = maxAge > 0 ? Math.min(rawAge, maxAge) : rawAge;
  const r = Math.min(100, Math.max(0, deprPerYear || 0));
  const rawDeprPct =
    deprMethod === "straight" ? effectiveAge * r : (1 - Math.pow(1 - r / 100, effectiveAge)) * 100;
  const deprPct = Math.min(Math.max(0, rawDeprPct), Math.max(0, Math.min(100, maxDepr)));
  const depreciation = (newCost * deprPct) / 100;
  return {
    areaInRateUnit,
    effectiveRate,
    effectiveAge,
    ageCapped,
    newCost,
    deprPct,
    depreciation,
    value: newCost - depreciation,
  };
}
