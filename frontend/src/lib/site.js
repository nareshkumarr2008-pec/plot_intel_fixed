// The PlotChoice website, linked from Plot Intel's home page. Set VITE_WEBSITE_URL at build time; when it is empty
// the link is not shown (local runs and the demo deploy).
export const WEBSITE_URL = (import.meta.env.VITE_WEBSITE_URL || "").trim();
