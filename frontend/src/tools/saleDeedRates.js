// The sale-deed rates the fetcher is configured with (STAMP_DUTY_PCT / REG_FEE_PCT), so the Tools calculator and
// the land report's guideline value always use the same numbers. Falls back to data/saleDeed.json when the
// fetcher cannot be reached; `live` says which one is shown.
import { useEffect, useState } from "react";
import { api } from "../lib/api.js";
import { SALE_DEED } from "./stampDuty.js";

export const RATES_URL = "/api/docs/guideline/rates";
const FALLBACK = { ...SALE_DEED, live: false };

let cached = null; // one request per page load

/** server answer -> {stampDutyPct, registrationFeePct, checked, source, live}; null when unusable */
export function ratesFrom(j) {
  const sd = Number(j?.stamp_duty_pct);
  const rf = Number(j?.reg_fee_pct);
  const ok = (x) => Number.isFinite(x) && x >= 0 && x <= 100;
  if (!ok(sd) || !ok(rf)) return null;
  return {
    stampDutyPct: sd,
    registrationFeePct: rf,
    checked: j.checked || SALE_DEED.checked,
    source: j.source || SALE_DEED.source,
    live: true,
  };
}

export function loadSaleDeedRates() {
  if (!cached)
    cached = api(RATES_URL)
      .then((j) => ratesFrom(j) || FALLBACK)
      .catch(() => {
        cached = null; // try again next time the calculator opens
        return FALLBACK;
      });
  return cached;
}

/** for tests */
export const resetSaleDeedRates = () => {
  cached = null;
};

export function useSaleDeedRates() {
  const [rates, setRates] = useState(FALLBACK);
  useEffect(() => {
    let on = true;
    loadSaleDeedRates().then((r) => on && r !== FALLBACK && setRates(r));
    return () => {
      on = false;
    };
  }, []);
  return rates;
}
