// Links into Plot Intel from outside (the PlotChoice website's service pages and its "Check a plot" form):
//   ?village=<LGD code>&survey=<number>               opens the buyer report of that survey
//   ?village=<name>&district=<name>&survey=<number>   the same, with the village named (resolved to its LGD code);
//                                                     a name that fits several villages opens the home search card
//                                                     filled in, with those villages to pick from
//   ?village=…&survey=…&service=ec                     …and then opens that service for it
//   ?service=ec                                        opens the map; the service opens on the first plot chosen
//   ?service=upload, ?tool=stamp                       open straight away, no plot needed
// services: ec patta fmb areg tslr guideline waqf ecourts tngis rera cmda railway bus upload
// tools:    stamp gains flat building area length price sro owner glossary
// Read once on load, then removed from the address bar so a reload or Back does not open it again.
import { openHomePage, openMapPage, openReportPage } from "./route.js";
import { DS } from "./dataSource.js";
import { useStore } from "../store/useStore.js";
import { goTo } from "../map/navigation.js";

// the ids of ToolsDialog's TOOLS (a test keeps them in step); not imported, so the calculators stay out of the first load
export const TOOL_IDS = ["stamp", "gains", "flat", "building", "area", "length", "price", "sro", "owner", "glossary"];

// name in the link: [dialog kind, its props, what the hint calls it]
export const SERVICES = {
  ec: ["ec", {}, "EC"],
  patta: ["eservices", { kind: "patta" }, "Patta"],
  fmb: ["eservices", { kind: "fmb" }, "FMB"],
  areg: ["eservices", { kind: "areg" }, "A-Register"],
  tslr: ["tslr", {}, "TSLR"],
  guideline: ["guideline", {}, "Guideline value"],
  waqf: ["waqf", {}, "Waqf lands"],
  ecourts: ["ecourts", {}, "Court cases"],
  tngis: ["tngis", {}, "Patta & FMB (TNGIS)"],
  rera: ["reraCmda", { authority: "RERA" }, "RERA approvals"],
  cmda: ["reraCmda", { authority: "CMDA" }, "CMDA approvals"],
  railway: ["transit", { mode: "railway" }, "Nearest railway station"],
  bus: ["transit", { mode: "bus" }, "Nearest bus stand"],
};

// dialogs that work without a plot on the map
export const STANDALONE = {
  upload: ["upload", {}],
};

/** what a query string asks for: { plot?, dialog?, name?, standalone? }, or null */
export function parseLink(search) {
  const q = new URLSearchParams(search);
  const village = q.get("village")?.trim();
  const survey = q.get("survey")?.trim();
  const district = q.get("district")?.trim();
  const plot = village && survey ? { village, survey, ...(district && { district }) } : null;
  const service = q.get("service")?.trim().toLowerCase();
  const tool = q.get("tool")?.trim().toLowerCase();
  if (service && Object.hasOwn(SERVICES, service)) {
    const [kind, props, name] = SERVICES[service];
    return plot ? { plot, dialog: [kind, props] } : { dialog: [kind, props], name };
  }
  if (plot) return { plot };
  if (service && Object.hasOwn(STANDALONE, service)) return { dialog: STANDALONE[service], standalone: true };
  if (TOOL_IDS.includes(tool)) return { dialog: ["tools", { tool }], standalone: true };
  return null;
}

/** resolves once the map has mounted and published its camera (mapApi) */
export function mapReady() {
  const now = useStore.getState().mapApi;
  if (now) return Promise.resolve(now);
  return new Promise((resolve) => {
    const stop = useStore.subscribe((s) => {
      if (!s.mapApi) return;
      stop();
      resolve(s.mapApi);
    });
  });
}

const LINK_KEYS = ["service", "tool", "village", "survey", "district"];

const same = (a, b) => String(a || "").trim().toLowerCase() === String(b || "").trim().toLowerCase();

/** the villages a link's name fits (with its district, when given); [] when the search fails */
export async function villageMatches(village, district = "") {
  try {
    const found = await DS.searchVillages(village);
    return found.filter((v) => same(v.name, village) && (!district || same(v.district, district)));
  } catch {
    return [];
  }
}

/**
 * the LGD code of a village given by code or by name (and district, when several villages share the name);
 * null when the name matches no village or more than one
 */
export async function villageCode(village, district = "") {
  if (/^\d+$/.test(village)) return village;
  const named = await villageMatches(village, district);
  return named.length === 1 ? String(named[0].code) : null;
}

function clearLink() {
  const url = new URL(location.href);
  if (!LINK_KEYS.some((k) => url.searchParams.has(k))) return;
  for (const k of LINK_KEYS) url.searchParams.delete(k);
  history.replaceState(history.state, "", url.pathname + url.search + url.hash);
}

/** a service needs a plot: ask for one, and open the service when the first plot is chosen */
function openOnFirstPlot({ dialog, name }) {
  useStore.getState().setHint(`Find the survey number, then ${name} opens for it.`);
  const stop = useStore.subscribe((s, prev) => {
    if (!s.parcel || s.parcel === prev.parcel) return;
    stop();
    s.openDialog(...dialog);
  });
  return stop;
}

/** act on the link Plot Intel was opened with */
export async function openLink() {
  const link = parseLink(location.search);
  clearLink();
  if (!link) return;
  if (link.standalone) return useStore.getState().openDialog(...link.dialog);
  if (link.plot && !link.dialog) {
    const { village, district = "", survey } = link.plot;
    if (/^\d+$/.test(village)) return openReportPage(village, survey);
    const matches = await villageMatches(village, district);
    if (matches.length === 1) return openReportPage(String(matches[0].code), survey);
    useStore.getState().setHomeSearch({ text: village, district, survey, matches });
    return openHomePage();
  }
  openMapPage();
  await mapReady();
  if (!link.plot) return openOnFirstPlot(link);
  const code = await villageCode(link.plot.village, link.plot.district);
  if (!code) return useStore.getState().setHint(`Choose village ${link.plot.village} in the search above.`);
  const p = await goTo(code, link.plot.survey);
  if (p && link.dialog) useStore.getState().openDialog(...link.dialog);
}
