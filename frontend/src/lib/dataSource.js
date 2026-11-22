// DATA SOURCE ADAPTER — the map UI only talks to this object.
// Today: our demo API (backend/server.py) over the TNGIS cadastral snapshot.
// Production: same contract, backed by PostGIS / approved TNGIS feed.
//
//   meta()                     -> {source, district, districts, bbox, parcels, villages, mode, loaded}
//   villagesInView(bbox, zoom) -> village outlines in view (district outlines when zoomed out)
//   parcelsInView(bbox)        -> GeoJSON survey polygons in the map view
//   tasmacInView(bbox)         -> GeoJSON points of TASMAC shops in the map view
//   getParcelAt(lng, lat)      -> ParcelInfo | null   (includes .tasmac and .nearby checks)
//   findParcel(villageCode, survey) -> ParcelInfo | null
//   searchVillages(text)       -> [{code, name, taluk, district, lng, lat}]
import { getJSON, enc } from "./api.js";

const box = (b, d = 6) => b.map((x) => x.toFixed(d)).join(",");

export const DS = {
  name: "TNGIS cadastral snapshot (demo)",
  meta: () => getJSON("/api/meta"),
  roads: () => getJSON("/api/roads"),
  parcelsInView: (b) => getJSON(`/api/parcels?bbox=${box(b)}`),
  // village outlines for the view (district outlines when zoomed far out in statewide mode)
  villagesInView: (b, z) =>
    getJSON(`/api/villagegeo?bbox=${box(b, 5)}&z=${z.toFixed(1)}`),
  tasmacInView: (b) => getJSON(`/api/tasmac?bbox=${box(b)}`),
  getParcelAt: (lng, lat) => getJSON(`/api/parcel?lng=${lng}&lat=${lat}`),
  findParcel: (village, survey) =>
    getJSON(`/api/find?village=${enc(village)}&survey=${enc(survey)}`),
  searchVillages: (q) => getJSON(`/api/villages?q=${enc(q)}`),
};
