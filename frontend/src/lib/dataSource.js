// The map's data contract. Every call is a GET to backend/server.py and throws on an error answer;
// the view loaders pass an AbortSignal so a request for a view the map has already left is cancelled.
//
//   meta()                          -> {source, districts, bbox, parcels, villages, ...}
//   roads()                         -> {highways, corridors} GeoJSON
//   villagesInView(bbox, zoom, o)   -> village outlines (district outlines when zoomed out)
//   parcelsInView(bbox, o)          -> survey polygons {features, truncated}
//   tasmacInView(bbox, o)           -> TASMAC shop points {features, truncated}
//   getParcelAt(lng, lat, o)        -> ParcelInfo | null
//   findParcel(villageCode, survey) -> ParcelInfo + {match: "exact" | "parent", requested, shown} | null
//   searchVillages(text)            -> [{code, name, taluk, district, lng, lat}]
import { api, getJSON, enc } from "./api.js";

/** Survey polygons come from one TNGIS snapshot; newer sub-divisions are not drawn. */
export const SNAPSHOT_DATE = "Dec 2024";
export const SURVEY_ATTRIBUTION = `Survey boundaries: TNGIS (Survey and Settlement Department), ${SNAPSHOT_DATE} snapshot via DataMeet. Indicative only, not for legal or survey use.`;

const box = (b, d = 6) => b.map((x) => x.toFixed(d)).join(",");

export const DS = {
  meta: () => getJSON("/api/meta"),
  roads: () => getJSON("/api/roads"),
  parcelsInView: (b, o) => getJSON(`/api/parcels?bbox=${box(b)}&labels=1`, o),
  villagesInView: (b, z, o) => getJSON(`/api/villagegeo?bbox=${box(b, 5)}&z=${z.toFixed(1)}`, o),
  tasmacInView: (b, o) => getJSON(`/api/tasmac?bbox=${box(b)}`, o),
  getParcelAt: (lng, lat, o) => getJSON(`/api/parcel?lng=${lng}&lat=${lat}`, o),
  findParcel: (village, survey) => getJSON(`/api/find?village=${enc(village)}&survey=${enc(survey)}`),
  surveySubdivisions: (parcel) =>
    api("/api/docs/tngis/survey-subdivisions-geom", {
      district_code: String(parcel.rev_codes.district),
      taluk_code: String(parcel.rev_codes.taluk),
      village_code: String(parcel.rev_codes.village),
      survey_no: String(parcel.survey_no).split("/")[0],
    }),
  searchVillages: (q, district = "") =>
    getJSON(district ? `/api/villages?all=1&q=${enc(q)}&district=${enc(district)}` : `/api/villages?all=1&q=${enc(q)}`),
  /** zone, registration district and SRO of villages named like `name` (TNREGINET lists cached by the fetcher) */
  findSro: (name, district = "") =>
    getJSON(`/api/docs/ec/find-village?name=${enc(name)}&district_hint=${enc(district)}`),
};
