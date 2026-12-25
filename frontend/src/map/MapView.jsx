// One MapLibre instance for the life of the component. Panels and dialogs reach it through the store:
// `mapApi` for camera moves, `basemap` / `layerOn` from the tools panel, `parcel` / `pin` / `group` for the selection.
import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { DS, SURVEY_ATTRIBUTION } from "../lib/dataSource.js";
import { useStore } from "../store/useStore.js";
import {
  LAYER_GROUPS,
  MAP_STYLE,
  addBaseLayers,
  addRoadLayers,
  addTasmacLayers,
  selectionData,
  setBasemap,
  setGroupVisible,
} from "./layers.js";
import { createLoaders, drawTasmacLink } from "./loaders.js";
import { createPicker, perFrame } from "./interaction.js";
import { PLOT_ZOOM } from "./navigation.js";
import { sameSub } from "../lib/subdivMatch.js";
import { rememberSub } from "../lib/subdiv.js";
import {
  allSubdivisionFeatures,
  allSubdivisionLabels,
  cachedSubdivision,
  loadSurveySubdivisions,
  loadViewportSubdivisions,
  subdivisionAtPoint,
  SUBDIVISION_ZOOM,
  surveyKey,
} from "./subdivisionShapes.js";

const SETTLE_MS = 250; // wait for the map to stop moving before loading the view
const MARKER_COLOR = "#2563eb";

function requestedSubFor(parcel, facts) {
  if (facts.subdiv_choice === "All") return "";
  return facts.subdiv_choice || facts.subdiv_used || parcel.subdiv || "";
}

function focusSubdivision(map, parcel, feature) {
  const { properties } = feature;
  useStore.getState().setFact(parcel, {
    subdiv_geom: {
      sub: properties.sub,
      geometry: feature.geometry,
      centroid: properties.centroid,
      area_sqm: properties.area_sqm,
      bbox: properties.bbox,
    },
    subdivision_message: "",
  });
  useStore.setState({ pin: { lng: properties.centroid[1], lat: properties.centroid[0] } });
  const [minX, minY, maxX, maxY] = properties.bbox;
  const leftPadding = Math.min(480, Math.max(30, map.getContainer().clientWidth * 0.6));
  map.fitBounds(
    [
      [minX, minY],
      [maxX, maxY],
    ],
    { padding: { top: 48, right: 48, bottom: 48, left: leftPadding }, maxZoom: 19, duration: 500 },
  );
}

export default function MapView() {
  const box = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const [ready, setReady] = useState(false);
  const parcel = useStore((s) => s.parcel);
  const pin = useStore((s) => s.pin);
  const group = useStore((s) => s.group);
  const loggedIn = useStore((s) => s.tngis.loggedIn);
  const subdivUsed = useStore((s) => (s.parcel ? s.facts[s.parcel.id]?.subdiv_used || "" : ""));
  const subdivChoice = useStore((s) => (s.parcel ? s.facts[s.parcel.id]?.subdiv_choice : undefined));
  const subdivGeom = useStore((s) => (s.parcel ? s.facts[s.parcel.id]?.subdiv_geom || null : null));
  const basemap = useStore((s) => s.basemap);
  const layerOn = useStore((s) => s.layerOn);

  useEffect(() => {
    const map = new maplibregl.Map({
      container: box.current,
      center: [78.4, 10.85], // all of Tamil Nadu until /api/meta gives the data's extent
      zoom: 6.3,
      maxZoom: 20,
      style: MAP_STYLE,
      attributionControl: { compact: false, customAttribution: SURVEY_ATTRIBUTION },
    });
    mapRef.current = map;
    let dead = false;
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-left");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");

    useStore.getState().setMapApi({
      flyTo: (o) => map.flyTo(o),
      fitBounds: (b, o) => map.fitBounds(b, o),
      fitPoints: (pts, o) => {
        const b = new maplibregl.LngLatBounds();
        pts.forEach((pt) => b.extend(pt));
        map.fitBounds(b, o);
      },
      width: () => map.getContainer().clientWidth,
    });

    const loaders = createLoaders(map);
    const pick = createPicker();
    const showCoords = perFrame((ll) => useStore.getState().setCoords(`${ll.lat.toFixed(6)}, ${ll.lng.toFixed(6)}`));
    let moveTimer = null;
    map.on("moveend", () => {
      clearTimeout(moveTimer);
      moveTimer = setTimeout(loaders.all, SETTLE_MS);
    });
    map.on("mousemove", (e) => showCoords(e.lngLat));
    let clickId = 0;
    map.on("click", async (e) => {
      const request = ++clickId;
      const { lng, lat } = e.lngLat;
      const state = useStore.getState();
      if (
        !state.adding &&
        state.layerOn.survey !== false &&
        map.getZoom() >= SUBDIVISION_ZOOM &&
        map.getLayer("subdivision-fill")
      ) {
        const feature = subdivisionAtPoint([lng, lat]);
        if (feature) {
          pick.cancel();
          const current = useStore.getState().parcel;
          const matches = (p) =>
            p &&
            String(p.lgd) === String(feature.properties.lgd) &&
            String(p.survey_no).split("/")[0] === String(feature.properties.survey_no);
          let target = current;
          if (!matches(current)) target = await DS.findParcel(feature.properties.lgd, feature.properties.survey_no).catch(() => null);
          if (request !== clickId || !target || target.id == null) return;
          const latest = useStore.getState().parcel;
          if (!latest || String(latest.id) !== String(target.id)) {
            useStore.getState().selectParcel(target, lng, lat);
          } else {
            useStore.setState({ pin: { lng, lat } });
          }
          rememberSub(target, feature.properties.sub);
          useStore.getState().setFact(target, {
            subdiv_geom: {
              sub: feature.properties.sub,
              geometry: feature.geometry,
              centroid: feature.properties.centroid,
              area_sqm: feature.properties.area_sqm,
              bbox: feature.properties.bbox,
            },
          });
          return;
        }
      }
      pick(lng, lat);
    });

    map.on("load", async () => {
      addBaseLayers(map);
      try {
        const rd = await DS.roads();
        if (dead) return;
        addRoadLayers(map, rd);
      } catch (e) {
        console.warn("roads layer", e);
      }
      try {
        addTasmacLayers(map); // a failure here must never stop the map
      } catch (e) {
        console.warn("tasmac layer", e);
      }
      if (dead) return;
      setReady(true);
      try {
        const m = await DS.meta();
        if (dead) return;
        useStore.getState().setMeta(m);
        const chosen = useStore.getState().parcel; // found from Tools before the map was first opened
        if (chosen?.centroid) map.jumpTo({ center: [chosen.centroid[1], chosen.centroid[0]], zoom: PLOT_ZOOM });
        else if (m.bbox)
          map.fitBounds(
            [
              [m.bbox[0], m.bbox[1]],
              [m.bbox[2], m.bbox[3]],
            ],
            { padding: 30, duration: 0 },
          );
      } catch {
        useStore.getState().setMeta(false);
      }
      loaders.all();
    });

    return () => {
      dead = true;
      clearTimeout(moveTimer);
      showCoords.cancel();
      pick.cancel();
      loaders.dispose();
      markerRef.current?.remove();
      markerRef.current = null;
      useStore.getState().setMapApi(null);
      setReady(false);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (ready) setBasemap(mapRef.current, basemap);
  }, [ready, basemap]);
  useEffect(() => {
    if (!ready) return;
    Object.keys(LAYER_GROUPS).forEach((g) => setGroupVisible(mapRef.current, g, layerOn[g]));
  }, [ready, layerOn]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const sync = () => {
      map.getSource("subdivisions").setData({ type: "FeatureCollection", features: allSubdivisionFeatures() });
      map.getSource("subdivision-labels").setData({ type: "FeatureCollection", features: allSubdivisionLabels() });
    };
    sync();
    let current = true;
    if (parcel) {
      loadSurveySubdivisions(parcel)
        .then((result) => {
          if (!current) return;
          sync();
          const requestedSub = requestedSubFor(parcel, {
            subdiv_choice: subdivChoice,
            subdiv_used: subdivUsed,
          });
          if (!requestedSub) return;
          const feature = cachedSubdivision(surveyKey(parcel), requestedSub);
          if (!feature) {
            const message =
              result.status === "need_login"
                ? "Sign in to TNGIS GI Viewer to check this subdivision's spatial boundary."
                : result.status === "rate_limited"
                  ? "TNGIS is limiting geometry requests. No exact boundary was verified; try again later."
                  : result.status === "not_ready"
                    ? "The TNGIS GI Viewer map is not ready yet. Subdivision geometry will be retried."
                    : result.status === "error"
                      ? "The TNGIS geometry request failed. No individual boundary is shown."
                  : result.status === "empty"
                    ? `No exact spatial boundary returned by TNGIS GI Viewer for ${parcel.survey_no}/${requestedSub}.`
                    : "TNGIS did not return valid subdivision geometry. No individual boundary is shown.";
            useStore.getState().setFact(parcel, {
              subdiv_geom: undefined,
              subdivision_message: message,
            });
            return;
          }
          focusSubdivision(map, parcel, feature);
        })
        .catch((error) => {
          if (current) {
            useStore.getState().setFact(parcel, {
              subdiv_geom: undefined,
              subdivision_message: `Could not load exact subdivision geometry: ${error.message}`,
            });
            console.warn("subdivision geometry", error);
          }
        });
    }
    return () => {
      current = false;
    };
  }, [ready, parcel, loggedIn, subdivUsed, subdivChoice]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    let serial = 0;
    let timer;
    let retryTimer;
    const stop = () => {
      serial += 1;
      clearTimeout(timer);
      clearTimeout(retryTimer);
    };
    const run = () => {
      stop();
      const id = serial;
      timer = setTimeout(async () => {
        try {
          await loadViewportSubdivisions(map, () => id !== serial, (target, result) => {
            if (result.status === "success") {
              map.getSource("subdivisions").setData({ type: "FeatureCollection", features: allSubdivisionFeatures() });
              map.getSource("subdivision-labels").setData({ type: "FeatureCollection", features: allSubdivisionLabels() });
            }
            const current = useStore.getState().parcel;
            if (!current || surveyKey(current) !== surveyKey(target)) return;
            const facts = useStore.getState().getFacts(current);
            const requestedSub = requestedSubFor(current, facts);
            if (!requestedSub) return;
            const feature = cachedSubdivision(surveyKey(current), requestedSub);
            if (result.status === "success" && feature) {
              if (!facts.subdiv_geom || !sameSub(facts.subdiv_geom.sub, requestedSub)) focusSubdivision(map, current, feature);
              return;
            }
            const message =
              result.status === "need_login"
                ? "Sign in to TNGIS GI Viewer to check this subdivision's spatial boundary."
                : result.status === "rate_limited"
                  ? "TNGIS is limiting geometry requests. No exact boundary was verified; try again later."
                  : result.status === "not_ready"
                    ? "The TNGIS GI Viewer map is not ready yet. Subdivision geometry will be retried."
                    : result.status === "error"
                      ? "The TNGIS geometry request failed. No individual boundary is shown."
                      : `No exact spatial boundary returned by TNGIS GI Viewer for ${current.survey_no}/${requestedSub}.`;
            if (facts.subdiv_geom || facts.subdivision_message !== message)
              useStore.getState().setFact(current, { subdiv_geom: undefined, subdivision_message: message });
          });
        } catch (error) {
          console.warn("viewport subdivisions", error);
        }
        if (id === serial) retryTimer = setTimeout(run, 46_000);
      }, 450);
    };
    const onSurveys = (event) => {
      if (event.sourceId === "surveys" && event.sourceDataType === "content" && !map.isMoving()) run();
    };
    map.on("movestart", stop);
    map.on("moveend", run);
    map.on("sourcedata", onSurveys);
    run();
    return () => {
      stop();
      map.off("movestart", stop);
      map.off("moveend", run);
      map.off("sourcedata", onSurveys);
    };
  }, [ready, loggedIn, layerOn.survey]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const selected = selectionData(parcel, group);
    const requestedSubdivision =
      subdivChoice === "All" ? "" : subdivChoice || subdivUsed || parcel?.subdiv || "";
    const hasExactSubdivision = subdivGeom && sameSub(subdivGeom.sub, requestedSubdivision);
    if (!group.length && selected.features.length && hasExactSubdivision) {
      selected.features[0].geometry = subdivGeom.geometry;
    } else if (!group.length && selected.features.length && requestedSubdivision) {
      selected.features = [];
    }
    map.getSource("selected").setData(selected);
    drawTasmacLink(map, parcel ? parcel.tasmac : null);
    if (!parcel || !pin || subdivChoice === "All" || (requestedSubdivision && !hasExactSubdivision)) {
      markerRef.current?.remove();
      markerRef.current = null;
    } else if (markerRef.current) markerRef.current.setLngLat([pin.lng, pin.lat]);
    else markerRef.current = new maplibregl.Marker({ color: MARKER_COLOR }).setLngLat([pin.lng, pin.lat]).addTo(map);
  }, [ready, parcel, pin, group, subdivGeom, subdivUsed, subdivChoice]);

  return <div id="map" ref={box} />;
}
