// ─────────────────────────────────────────────────────────────
// DATA SOURCE ADAPTER — the map UI only talks to this object.
// Today: our demo API (server.py) over the TNGIS cadastral snapshot.
// Production: same contract, backed by PostGIS / approved TNGIS feed.
//
//   meta()                    -> {source, district, bbox, parcels, villages}
//   villagesInView(bbox, zoom) -> village outlines in view (district outlines when zoomed out)
//   parcelsInView(bbox)       -> GeoJSON survey polygons in the map view
//   tasmacInView(bbox)        -> GeoJSON points of TASMAC shops in the map view
//   getParcelAt(lng, lat)     -> ParcelInfo | null   (includes .tasmac: distance to the nearest shops)
//   findParcel(villageCode, survey) -> ParcelInfo | null
//   searchVillages(text)      -> [{code, name, taluk, lng, lat}]
// ─────────────────────────────────────────────────────────────
const getJSON = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
};

window.DATA_SOURCE = {
  name: "TNGIS cadastral snapshot (demo)",
  villagesUrl: "data/villages.geojson",
  meta: () => getJSON("/api/meta"),
<<<<<<< HEAD
  parcelsInView: (b) =>
    getJSON(`/api/parcels?bbox=${b.map((x) => x.toFixed(6)).join(",")}`),
  // village outlines for the view (district outlines when zoomed far out in statewide mode)
  villagesInView: (b, z) =>
    getJSON(
      `/api/villagegeo?bbox=${b.map((x) => x.toFixed(5)).join(",")}&z=${z.toFixed(1)}`,
    ),
=======
  parcelsInView: b => getJSON(`/api/parcels?bbox=${b.map(x => x.toFixed(6)).join(",")}`),
  tasmacInView: b => getJSON(`/api/tasmac?bbox=${b.map(x => x.toFixed(6)).join(",")}`),
>>>>>>> f0c3deb719364452b4295dc2df01226e6fd09b10
  getParcelAt: (lng, lat) => getJSON(`/api/parcel?lng=${lng}&lat=${lat}`),
  findParcel: (village, survey) =>
    getJSON(
      `/api/find?village=${encodeURIComponent(village)}&survey=${encodeURIComponent(survey)}`,
    ),
  searchVillages: (q) => getJSON(`/api/villages?q=${encodeURIComponent(q)}`),
};
