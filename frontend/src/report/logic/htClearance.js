// Clearances a building must keep from an overhead line, by the line's voltage: CEA (Measures relating to Safety
// and Electric Supply) Regulations, 2023 (gazette of 8 June 2023), regulation 63, sub-regulations (2) and (3).

/**
 * { horizontal_m, vertical_m } for an AC line of `kv` kilovolts, or null when the voltage is not known (0) or is 650 V
 * or less. Horizontal: from the nearest conductor at its widest swing in the wind. Vertical: above the building's
 * highest part, at the line's lowest sag. Above 33 kV both grow by 0.3 m for every further 33 kV or part of it.
 */
export function clearance(kv) {
  const v = Number(kv);
  if (!(v > 0.65)) return null;
  if (v <= 11) return { horizontal_m: 1.2, vertical_m: 3.7 };
  if (v <= 33) return { horizontal_m: 2.0, vertical_m: 3.7 };
  const steps = Math.ceil((v - 33) / 33 - 1e-9);
  const r = (x) => Math.round(x * 10) / 10;
  return { horizontal_m: r(2.0 + 0.3 * steps), vertical_m: r(3.7 + 0.3 * steps) };
}

/** "at least 2.9 m sideways from the nearest wire of the 110 kV line", or "" when the voltage is not known */
export function clearanceText(kv) {
  const c = clearance(kv);
  return c ? `at least ${c.horizontal_m} m sideways from the nearest wire of the ${kv} kV line` : "";
}
