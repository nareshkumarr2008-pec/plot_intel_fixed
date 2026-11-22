// Single shared store (zustand). React components subscribe with selectors; async flows (dialogs, the
// land-report chain) call useStore.getState().action(...) from outside React.
//
// Replaces the old globals: `current` (selected plot), Docs FACTS + localStorage cache, the #docModal
// element and the `chain` state.
import { create } from "zustand";
import { plotKey } from "../lib/format.js";

// ---- Saved records: every fetched document is kept in this browser for 30 days, per survey,
// so the same plot never costs another OTP / captcha. Stays on this computer only.
const CACHE_KEY = "pc_saved_records_v1",
  CACHE_DAYS = 30,
  CACHE_MAX = 300;
const DAY = 864e5;
/** the fact keys worth keeping between visits (everything else is session-only) */
export const KEEP = ["ec", "loans", "patta", "areg", "tslr", "waqf", "fmb", "subdiv_used"];

const readCache = () => {
  try {
    return JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
  } catch {
    return {};
  }
};
const writeCache = (c) => {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(c));
  } catch {
    /* storage full / off */
  }
};
function loadSaved(p) {
  const hit = readCache()[plotKey(p)];
  if (!hit || Date.now() - hit.saved > CACHE_DAYS * DAY) return {};
  return { ...hit.facts, _saved: hit.saved };
}
function persist(p, facts) {
  if (!p || p.id == null || !p.survey_no || !facts) return;
  const f = {};
  KEEP.forEach((k) => {
    if (facts[k] !== undefined) f[k] = facts[k];
  });
  if (!Object.keys(f).length) return;
  const c = readCache();
  c[plotKey(p)] = { saved: Date.now(), facts: f };
  const keys = Object.keys(c)
    .filter((k) => Date.now() - c[k].saved <= CACHE_DAYS * DAY)
    .sort((a, b) => c[b].saved - c[a].saved)
    .slice(0, CACHE_MAX); // drop old / extra entries
  writeCache(Object.fromEntries(keys.map((k) => [k, c[k]])));
}

const NO_FACTS = Object.freeze({});

export const useStore = create((set, get) => ({
  // ---------------- selected plot ----------------
  /** ParcelInfo from /api/parcel or /api/find (see lib/dataSource.js), or null */
  parcel: null,
  /** where the user clicked / the plot centroid: {lng, lat} */
  pin: null,
  selectParcel: (parcel, lng, lat) => {
    set((s) => ({
      parcel,
      pin: { lng, lat },
      // saved records for this survey (no new OTP): hydrate once per plot
      facts: s.facts[parcel.id] ? s.facts : { ...s.facts, [parcel.id]: loadSaved(parcel) },
    }));
  },
  clearParcel: () => set({ parcel: null, pin: null }),

  // ---------------- facts (EC, loans, Patta, FMB, TNGIS, guideline, Waqf, A-Register, TSLR, ...) ----------------
  // Keyed by parcel.id. Always replace, never mutate: components re-render from these.
  facts: {},
  /** facts for a plot ({} if none). Safe outside React; in React prefer useFacts(). */
  getFacts: (p) => (p ? (get().facts[p.id] ?? NO_FACTS) : NO_FACTS),
  /** setFact(p, "loans", r) or setFact(p, { loans: r, ec: e }) - saves the keepable ones to localStorage */
  setFact: (p, keyOrPatch, value) => {
    if (!p) return;
    const patch = typeof keyOrPatch === "string" ? { [keyOrPatch]: value } : keyOrPatch;
    const next = { ...(get().facts[p.id] || loadSaved(p)), ...patch };
    set((s) => ({ facts: { ...s.facts, [p.id]: next } }));
    persist(p, next);
  },
  /** "Forget them and fetch fresh": drop the saved records for this plot */
  forgetFacts: (p) => {
    const c = readCache();
    delete c[plotKey(p)];
    writeCache(c);
    set((s) => {
      const facts = { ...s.facts };
      delete facts[p.id];
      return { facts };
    });
  },

  // ---------------- dialogs (one at a time) ----------------
  /** {kind, props} - kind is a key of docs/registry.js (ec, eservices, tslr, tngis, guideline, waqf, upload, runReport) */
  dialog: null,
  openDialog: (kind, props = {}) => set({ dialog: { kind, props, n: (get().dialog?.n || 0) + 1 } }),
  /**
   * Close the open dialog. byUser=true (X, backdrop, Esc) also stops a running land-report chain,
   * exactly like the old closeByUser().
   */
  closeDialog: ({ byUser = false } = {}) =>
    set(byUser ? { dialog: null, chain: null } : { dialog: null }),

  /** land-report run: {steps: ["ec","tngis",...], i} or null. Driven by docs/chain.js */
  chain: null,
  setChain: (chain) => set({ chain }),

  // ---------------- land report preview ----------------
  /** {parcel, facts} being shown in the report modal, or null. Opened via report/openReport.js */
  report: null,
  setReport: (report) => set({ report }),

  // ---------------- TNGIS GI Viewer login (badge + dialogs) ----------------
  tngis: { configured: false, loggedIn: false },
  setTngis: (patch) => set((s) => ({ tngis: { ...s.tngis, ...patch } })),

  // ---------------- footer / hint messages ----------------
  hint: "Click on the map to know more details",
  status: "",
  setHint: (hint) => set({ hint }),
  setStatus: (status) => set({ status }),

  // ---------------- map controller (set by <MapView>) ----------------
  /**
   * {flyTo(opts), fitBounds([[w,s],[e,n]], opts), fitPoints([[lng,lat],...], opts), width()}
   * - null until the map exists
   */
  mapApi: null,
  setMapApi: (mapApi) => set({ mapApi }),

  // ---------------- map UI state (tools panel, header, footer) ----------------
  /** /api/meta answer: {source, districts, bbox, parcels, villages, ...}; null until loaded, false if unreachable */
  meta: null,
  setMeta: (meta) => set({ meta }),
  basemap: "Satellite",
  setBasemap: (basemap) => set({ basemap }),
  layerOn: { village: true, survey: true, roads: true, tasmac: true, labels: true },
  setLayerOn: (key, on) => set((s) => ({ layerOn: { ...s.layerOn, [key]: on } })),
  /** "lat, lng" under the cursor (footer) */
  coords: "—",
  setCoords: (coords) => set({ coords }),
}));

/** facts of a plot, re-rendering when they change */
export const useFacts = (p) => useStore((s) => (p ? (s.facts[p.id] ?? NO_FACTS) : NO_FACTS));
