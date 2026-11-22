import { factsForAI } from "./factsForAI.js";

/** POST /api/docs/report/summary body (as a plain object; JSON.stringify it). No owner names inside. */
export const summaryRequest = (p, f, sc) => ({ facts: factsForAI(p, f, sc) });
