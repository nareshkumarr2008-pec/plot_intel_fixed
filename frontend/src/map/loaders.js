// View-driven data loading for the map: village outlines, survey polygons and TASMAC shop points.
// Each loader remembers the box it last loaded (we fetch a margin around the view) and skips the request
// while the view stays inside it; a request counter drops answers that arrive out of order.
// Ported 1:1 from the legacy loadVillages / loadSurveys / loadTasmac.
import { DS } from "../lib/dataSource.js";
import { kmText } from "../lib/format.js";
import { useStore } from "../store/useStore.js";
import { EMPTY, SURVEY_MIN_ZOOM, SURVEY_DETAIL_ZOOM, TASMAC_MIN_ZOOM } from "./layers.js";

const viewOf = (map) => {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
};
const inside = (view, box) => view[0] >= box[0] && view[1] >= box[1] && view[2] <= box[2] && view[3] <= box[3];
const padded = (view, f) => {
  const px = (view[2] - view[0]) * f,
    py = (view[3] - view[1]) * f;
  return [view[0] - px, view[1] - py, view[2] + px, view[3] + py];
};

export function createLoaders(map) {
  const st = () => useStore.getState();
  const live = () => !map._removed;

  // village outlines for the current view (statewide: only what's on screen; district outlines when zoomed out)
  let vReq = 0,
    vLoaded = null;
  async function loadVillages() {
    const view = viewOf(map),
      z = map.getZoom();
    const level = z < 9 ? "district" : "village";
    if (vLoaded && vLoaded.level === level && inside(view, vLoaded.box)) return;
    const box = padded(view, 0.6);
    const id = ++vReq;
    try {
      const fc = await DS.villagesInView(box, z);
      if (id !== vReq || !live()) return;
      vLoaded = { box: level === "district" ? [-180, -90, 180, 90] : box, level };
      map.getSource("villages").setData(fc);
      map.getSource("village-labels").setData(fc);
    } catch (e) {
      console.warn("villages", e);
    }
  }

  // survey polygons for the current view
  let reqId = 0,
    loaded = null;
  async function loadSurveys() {
    const z = map.getZoom();
    if (z < SURVEY_MIN_ZOOM) {
      loaded = null;
      map.getSource("surveys").setData(EMPTY);
      map.getSource("survey-labels").setData(EMPTY);
      st().setHint("Zoom in to see survey plots");
      return;
    }
    st().setHint(z < 15.5 ? "Zoom in for survey numbers · click a plot for details" : "Click on the map to know more details");
    const view = viewOf(map);
    // already have parcels for this view (we load a margin around it): no new request
    // (zoomed-out data has lighter outlines, so reload when crossing into the detailed zoom)
    const detail = z >= SURVEY_DETAIL_ZOOM;
    if (loaded && !loaded.truncated && loaded.detail === detail && inside(view, loaded.box)) return;
    const box = padded(view, detail ? 0.5 : 0.12); // smaller margin when zoomed out: far more plots per screen
    const id = ++reqId;
    st().setStatus("loading…");
    try {
      const fc = await DS.parcelsInView(box, z);
      if (id !== reqId || !live()) return;
      loaded = { box, truncated: fc.truncated, detail };
      map.getSource("surveys").setData(fc);
      map.getSource("survey-labels").setData(fc);
      st().setStatus(`${fc.features.length.toLocaleString()} parcels in view${fc.truncated ? " (zoom in for all)" : ""}`);
    } catch (e) {
      st().setStatus("⚠ " + e.message);
    }
  }

  // TASMAC shop points for the current view (a few hundred at most), loaded the same way as the surveys
  let tasmacReq = 0,
    tasmacBox = null;
  const setTasmac = (fc) => {
    map.getSource("tasmac").setData(fc);
    map.getSource("tasmac-labels").setData(fc);
  };
  async function loadTasmac() {
    if (!map.getSource("tasmac-link-labels")) return; // the layers failed to build: leave the map as it is
    if (map.getZoom() < TASMAC_MIN_ZOOM) {
      if (tasmacBox) {
        tasmacBox = null;
        setTasmac(EMPTY);
      }
      return;
    }
    const view = viewOf(map);
    if (tasmacBox && inside(view, tasmacBox)) return;
    const box = padded(view, 0.5);
    const id = ++tasmacReq;
    try {
      const fc = await DS.tasmacInView(box);
      if (id !== tasmacReq || !live()) return;
      tasmacBox = fc.truncated ? null : box; // too many for one request: ask again after the next move
      setTasmac(fc);
    } catch (e) {
      console.warn("tasmac layer", e);
    }
  }

  return {
    loadVillages,
    loadSurveys,
    loadTasmac,
    all: () => {
      loadVillages();
      loadSurveys();
      loadTasmac();
    },
  };
}

/**
 * Dashed line on the map from the plot boundary to the nearest operating TASMAC shop, with its distance.
 * Pass null to clear it.
 */
export function drawTasmacLink(map, t) {
  if (!map.getSource("tasmac-link-labels")) return;
  const n = t && t.status === "ok" ? t.nearest : null;
  const feats = [],
    line = [];
  if (n) {
    feats.push({
      type: "Feature",
      properties: { no: n.no },
      geometry: { type: "Point", coordinates: [n.lon, n.lat] },
    });
    if (n.link) {
      const ln = {
        type: "Feature",
        properties: { d: kmText(n.distance_m) },
        geometry: { type: "LineString", coordinates: n.link },
      };
      feats.push(ln);
      line.push(ln);
    }
  }
  map.getSource("tasmac-link").setData({ type: "FeatureCollection", features: feats });
  map.getSource("tasmac-link-labels").setData({ type: "FeatureCollection", features: line });
}
