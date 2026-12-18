// Comparing sub-division codes, kept apart from lib/subdiv.js so the store can use it without an import cycle.
const alnum = (s) => String(s || "").toUpperCase().replace(/[^0-9A-Z]/g, "");

/** "1/A2" and "1a2" are the same sub-division */
export const sameSub = (a, b) => alnum(a) === alnum(b);
