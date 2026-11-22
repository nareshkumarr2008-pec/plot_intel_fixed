/** Verdict class for the risk level: HIGH -> "bad", MEDIUM -> "warn", else "good". */
export const verdictClass = (level) => (level === "HIGH" ? "bad" : level === "MEDIUM" ? "warn" : "good");
