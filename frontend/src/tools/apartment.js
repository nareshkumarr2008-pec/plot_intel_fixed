// Value of a flat for registration in Tamil Nadu (pure, no React).
//
// Two ways, both from published figures the person enters (tnreginet.gov.in has no public, no-login lookup of a
// building's composite value that this app can read; checked Nov 2026):
//  - composite: the composite (land + building) rate per sq ft notified for the street or building x the flat's area
//  - uds: the land guideline rate x the flat's undivided share of land (UDS), plus the building value of the flat
// Stamp duty and the registration fee are then charged on the higher of that value and the price (stampDuty.js).
import { PWD_MAX_AGE_YEARS, buildingValue } from "./buildingValue.js";

/** undivided share of land: the plot's land area split in the ratio of the flat's area to all flats' area */
export function udsShare(landArea, flatArea, allFlatsArea) {
  if (!(landArea > 0) || !(flatArea > 0) || !(allFlatsArea > 0) || flatArea > allFlatsArea) return null;
  return (landArea * flatArea) / allFlatsArea;
}

/**
 * Tamil Nadu stamp duty slabs for first sale of a new flat by a builder (G.O. Ms. No. 131, Dec 2023):
 *   up to Rs 50 lakh -> 4%, Rs 50 lakh to Rs 3 crore -> 5%, above Rs 3 crore -> 7% (+ 2% registration fee).
 */
export function tnFlatCompositeRates(baseValue, fallbackRates = { stampDutyPct: 7, registrationFeePct: 2 }) {
  const v = baseValue || 0;
  const stampDutyPct = v <= 5_000_000 ? 4 : v <= 30_000_000 ? 5 : 7;
  return {
    ...fallbackRates,
    stampDutyPct,
    registrationFeePct: fallbackRates?.registrationFeePct ?? 2,
  };
}

/**
 * @param {object} p
 *   method "composite": compositeRate (Rs per sq ft), area (sq ft)
 *   method "uds": landRate (Rs per sq ft), uds (sq ft), builtUp (sq ft), allFlats (sq ft),
 *                 buildingRate (Rs per buildingRateUnit), buildingRateUnit ("sqft"|"sqm"),
 *                 age, deprPerYear, maxDepr, maxAge, deprMethod, regionPct
 * @returns {{error?, landValue, buildingValue, deprPct?, ageCapped?, value}}
 */
export function apartmentValue(p) {
  if (p.method === "composite") {
    if (!(p.compositeRate > 0) || !(p.area > 0)) return { error: "Enter the composite rate and the flat's area." };
    return { landValue: null, buildingValue: null, value: p.compositeRate * p.area };
  }
  if (!(p.uds > 0) && p.builtUp > 0 && p.allFlats > 0 && p.builtUp > p.allFlats) {
    return { error: "Flat built-up area cannot be greater than all flats' area." };
  }
  if (!(p.landRate > 0) || !(p.uds > 0)) return { error: "Enter the land guideline rate and the UDS." };
  const landValue = p.landRate * p.uds;
  const b =
    p.builtUp > 0 && p.buildingRate > 0
      ? buildingValue({
          area: p.builtUp,
          areaUnit: "sqft",
          rate: p.buildingRate,
          rateUnit: p.buildingRateUnit || "sqft",
          age: p.age || 0,
          deprPerYear: p.deprPerYear || 0,
          maxDepr: p.maxDepr ?? 100,
          maxAge: p.maxAge ?? PWD_MAX_AGE_YEARS,
          deprMethod: p.deprMethod || "compound",
          regionPct: p.regionPct || 0,
        })
      : null;
  return {
    landValue,
    buildingValue: b ? b.value : 0,
    deprPct: b ? b.deprPct : 0,
    ageCapped: b ? b.ageCapped : false,
    value: landValue + (b ? b.value : 0),
  };
}
