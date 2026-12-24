// Pages, kept in the hash so the app stays one static page (no server routes) and Back works:
//   ""                          home
//   #map                        the map
//   #login                      Tamil Nilam / GI Viewer login page
//   #report/<village>/<survey>  the buyer report of one survey (village = LGD code)
//   #sample                     the sample report (made-up records)
import { useEffect, useState } from "react";

export const MAP_HASH = "#map";
export const LOGIN_HASH = "#login";
export const SAMPLE_HASH = "#sample";
const REPORT_PREFIX = "#report/";

const hashNow = () => (typeof location !== "undefined" ? location.hash : "");

/** { page: "home" | "map" | "login" | "report" | "sample", village?, survey? } for a location hash */
export function parseHash(hash) {
  if (hash === MAP_HASH) return { page: "map" };
  if (hash === LOGIN_HASH) return { page: "login" };
  if (hash === SAMPLE_HASH) return { page: "sample" };
  if (hash?.startsWith(REPORT_PREFIX)) {
    const [v, ...rest] = hash.slice(REPORT_PREFIX.length).split("/");
    const village = decodeURIComponent(v || "").trim();
    const survey = decodeURIComponent(rest.join("/")).trim();
    if (village && survey) return { page: "report", village, survey };
  }
  return { page: "home" };
}

/** "#report/629418/148%2F2" */
export const reportHash = (village, survey) =>
  `${REPORT_PREFIX}${encodeURIComponent(String(village).trim())}/${encodeURIComponent(String(survey).trim())}`;

export const isMapPage = () => hashNow() === MAP_HASH;

export function openMapPage() {
  if (!isMapPage()) location.hash = MAP_HASH;
}

export function openHomePage() {
  if (hashNow()) location.hash = "";
}

export function openLoginPage() {
  if (hashNow() !== LOGIN_HASH) location.hash = LOGIN_HASH;
}

export function openReportPage(village, survey) {
  location.hash = reportHash(village, survey);
}

/** the page shown now, re-rendering when it changes */
export function useRoute() {
  const [route, setRoute] = useState(() => parseHash(hashNow()));
  useEffect(() => {
    const sync = () => setRoute(parseHash(hashNow()));
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  return route;
}

/** true while the map page is shown */
export function useMapPage() {
  return useRoute().page === "map";
}
