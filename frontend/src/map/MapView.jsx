// The map: one MapLibre instance for the life of the component. Everything else (panels, dialogs) talks to it
// through the store: `mapApi` for camera moves, `basemap` / `layerOn` for the tools panel, `parcel` / `pin` for
// the selected plot (outline, marker and the TASMAC link line).
import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { DS } from "../lib/dataSource.js";
import { useStore } from "../store/useStore.js";
import {
  EMPTY,
  LAYER_GROUPS,
  MAP_STYLE,
  addBaseLayers,
  addRoadLayers,
  addTasmacLayers,
  setBasemap,
  setGroupVisible,
} from "./layers.js";
import { createLoaders, drawTasmacLink } from "./loaders.js";

export default function MapView() {
  const box = useRef(null);
  const mapRef = useRef(null);
  const [ready, setReady] = useState(false);
  const markerRef = useRef(null);
  const parcel = useStore((s) => s.parcel);
  const pin = useStore((s) => s.pin);
  const basemap = useStore((s) => s.basemap);
  const layerOn = useStore((s) => s.layerOn);

  // ---- create the map once
  useEffect(() => {
    const map = new maplibregl.Map({
      container: box.current,
      center: [78.4, 10.85], // whole of Tamil Nadu; refined from the server's data once it answers
      zoom: 6.3,
      maxZoom: 20,
      style: MAP_STYLE,
    });
    mapRef.current = map;
    let dead = false;
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-left");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");

    const st = useStore.getState();
    st.setMapApi({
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
    let moveTimer = null;
    map.on("moveend", () => {
      clearTimeout(moveTimer);
      moveTimer = setTimeout(loaders.all, 250); // wait until the map settles
    });
    map.on("mousemove", (e) => useStore.getState().setCoords(`${e.lngLat.lat.toFixed(6)}, ${e.lngLat.lng.toFixed(6)}`));
    map.on("click", async (e) => {
      const { lng, lat } = e.lngLat;
      try {
        const p = await DS.getParcelAt(lng, lat);
        if (p) useStore.getState().selectParcel(p, lng, lat);
        else useStore.getState().clearParcel();
      } catch (err) {
        useStore.getState().setStatus("⚠ " + err.message);
      }
    });

    map.on("load", async () => {
      addBaseLayers(map);
      // road widening layers
      try {
        const rd = await DS.roads();
        if (dead) return;
        addRoadLayers(map, rd);
      } catch (e) {
        console.warn("roads layer", e);
      }
      // TASMAC shops: a failure here must never stop the map
      try {
        addTasmacLayers(map);
      } catch (e) {
        console.warn("tasmac layer", e);
      }
      if (dead) return;
      setReady(true); // basemap, visibility toggles and the selection take over from here
      try {
        const m = await DS.meta();
        if (dead) return;
        useStore.getState().setMeta(m);
        // start view: everything that is loaded (all of Tamil Nadu in statewide mode)
        if (m.bbox)
          map.fitBounds(
            [
              [m.bbox[0], m.bbox[1]],
              [m.bbox[2], m.bbox[3]],
            ],
            { padding: 30, duration: 0 },
          );
      } catch (e) {
        useStore.getState().setMeta(false);
      }
      loaders.all();
    });

    return () => {
      dead = true;
      clearTimeout(moveTimer);
      markerRef.current?.remove();
      markerRef.current = null;
      useStore.getState().setMapApi(null);
      setReady(false);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // ---- basemap and layer checkboxes
  useEffect(() => {
    if (ready) setBasemap(mapRef.current, basemap);
  }, [ready, basemap]);
  useEffect(() => {
    if (!ready) return;
    Object.keys(LAYER_GROUPS).forEach((g) => setGroupVisible(mapRef.current, g, layerOn[g]));
  }, [ready, layerOn]);

  // ---- the selected plot: outline, red marker, TASMAC link line
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    markerRef.current?.remove();
    markerRef.current = null;
    if (!parcel) {
      map.getSource("selected").setData(EMPTY);
      drawTasmacLink(map, null);
      return;
    }
    map.getSource("selected").setData({ type: "Feature", properties: {}, geometry: parcel.geometry });
    drawTasmacLink(map, parcel.tasmac);
    if (pin) markerRef.current = new maplibregl.Marker({ color: "#e53935" }).setLngLat([pin.lng, pin.lat]).addTo(map);
  }, [ready, parcel, pin]);

  return <div id="map" ref={box} />;
}
