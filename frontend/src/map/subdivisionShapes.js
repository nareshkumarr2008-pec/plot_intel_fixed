import { DS } from "../lib/dataSource.js";
import { useStore } from "../store/useStore.js";
import { sameSub } from "../lib/subdivMatch.js";

export const SUBDIVISION_ZOOM = 16.5;

const MAX_CACHED_SURVEYS = 512;
const VIEW_BATCH_SIZE = 6;
const MAX_VIEW_SURVEYS = 18; // prioritize closest 18 surveys around viewport center
const BATCH_PAUSE_MS = 150;
const EMPTY_TTL_MS = 10 * 60_000; // avoid re-polling surveys with no TNGIS outline every 46 s (prevents 429 storms)
const RATE_LIMIT_BACKOFF_MS = 60_000;
const EARTH_RADIUS_M = 6_371_008.8;
const loaded = new Map();
const emptyUntil = new Map();
const needLoginUntil = new Map();
const inFlight = new Map();
let rateLimitedUntil = 0;

export const surveyKey = (p) => `${p?.lgd || ""}/${String(p?.survey_no || "").split("/")[0]}`;

function cleanCode(value) {
  const code = String(value || "").trim();
  return /^[A-Za-z0-9][A-Za-z0-9/-]{0,19}$/.test(code) ? code : "";
}

function positions(value, out = []) {
  if (!Array.isArray(value)) return out;
  if (value.length >= 2 && Number.isFinite(value[0]) && Number.isFinite(value[1])) {
    if (value[0] >= -180 && value[0] <= 180 && value[1] >= -90 && value[1] <= 90)
      out.push([value[0], value[1]]);
    return out;
  }
  value.forEach((item) => positions(item, out));
  return out;
}

function ringMetrics(ring, referenceLat) {
  if (!Array.isArray(ring) || ring.length < 4) return { area: 0, center: null, sphericalArea: 0 };
  const scaleX = Math.cos((referenceLat * Math.PI) / 180) * EARTH_RADIUS_M;
  const projected = ring
    .filter((point) => Array.isArray(point) && Number.isFinite(point[0]) && Number.isFinite(point[1]))
    .map(([lon, lat]) => [((lon * Math.PI) / 180) * scaleX, ((lat * Math.PI) / 180) * EARTH_RADIUS_M]);
  if (projected.length < 4) return { area: 0, center: null, sphericalArea: 0 };
  let crossSum = 0;
  let xSum = 0;
  let ySum = 0;
  for (let i = 0; i < projected.length; i++) {
    const [x2, y2] = projected[i];
    const [x1, y1] = projected[(i + projected.length - 1) % projected.length];
    const cross = x1 * y2 - x2 * y1;
    crossSum += cross;
    xSum += (x1 + x2) * cross;
    ySum += (y1 + y2) * cross;
  }
  let sphericalSum = 0;
  for (let i = 0; i < ring.length; i++) {
    const current = ring[i];
    const previous = ring[(i + ring.length - 1) % ring.length];
    if (!Array.isArray(current) || !Array.isArray(previous)) continue;
    const lon1 = (previous[0] * Math.PI) / 180;
    const lat1 = (previous[1] * Math.PI) / 180;
    const lon2 = (current[0] * Math.PI) / 180;
    const lat2 = (current[1] * Math.PI) / 180;
    sphericalSum += (lon2 - lon1) * (2 + Math.sin(lat1) + Math.sin(lat2));
  }
  return {
    area: Math.abs(crossSum / 2),
    center: Math.abs(crossSum) > 1e-8 ? [xSum / (3 * crossSum), ySum / (3 * crossSum)] : null,
    sphericalArea: Math.abs((sphericalSum * EARTH_RADIUS_M * EARTH_RADIUS_M) / 2),
  };
}

export function subdivisionMetrics(geometry) {
  const allPositions = positions(geometry?.coordinates);
  if (allPositions.length < 4) return null;
  const referenceLat = allPositions.reduce((sum, point) => sum + point[1], 0) / allPositions.length;
  const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
  if (!Array.isArray(polygons)) return null;
  let area = 0;
  let sphericalArea = 0;
  let weightedX = 0;
  let weightedY = 0;
  for (const polygon of polygons) {
    if (!Array.isArray(polygon)) continue;
    polygon.forEach((ring, index) => {
      const metric = ringMetrics(ring, referenceLat);
      if (!metric.area) return;
      const sign = index === 0 ? 1 : -1;
      area += sign * metric.area;
      sphericalArea += sign * metric.sphericalArea;
      if (metric.center) {
        weightedX += sign * metric.area * metric.center[0];
        weightedY += sign * metric.area * metric.center[1];
      }
    });
  }
  let centroid;
  if (area > 0) {
    const scaleX = Math.cos((referenceLat * Math.PI) / 180) * EARTH_RADIUS_M;
    const lon = scaleX ? ((weightedX / area / scaleX) * 180) / Math.PI : allPositions[0][0];
    const lat = ((weightedY / area / EARTH_RADIUS_M) * 180) / Math.PI;
    centroid = [Number(lat.toFixed(6)), Number(lon.toFixed(6))];
  } else {
    centroid = [
      Number((allPositions.reduce((sum, point) => sum + point[1], 0) / allPositions.length).toFixed(6)),
      Number((allPositions.reduce((sum, point) => sum + point[0], 0) / allPositions.length).toFixed(6)),
    ];
  }
  const bbox = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [lon, lat] of allPositions) {
    bbox[0] = Math.min(bbox[0], lon);
    bbox[1] = Math.min(bbox[1], lat);
    bbox[2] = Math.max(bbox[2], lon);
    bbox[3] = Math.max(bbox[3], lat);
  }
  return {
    area_sqm: Number(Math.max(0, sphericalArea).toFixed(2)),
    centroid,
    bbox,
  };
}

export function normalizeSubdivisionFeatures(result, parcel) {
  const raw = result?.features?.features;
  if (!Array.isArray(raw)) return { polygons: [], labels: [] };
  const key = surveyKey(parcel);
  const baseSurvey = String(parcel.survey_no).split("/")[0];
  const polygons = [];
  const labelsBySub = new Map(
    (result?.labels?.features || []).map((feature) => [String(feature.properties?.sub || "").toUpperCase(), feature]),
  );
  for (const feature of raw) {
    const sub = cleanCode(feature?.properties?.sub);
    if (!sub || !["Polygon", "MultiPolygon"].includes(feature?.geometry?.type)) continue;
    const reportedSurvey = feature.properties?.survey_no || feature.properties?.survey_number;
    if (reportedSurvey && String(reportedSurvey).split("/")[0].toUpperCase() !== baseSurvey.toUpperCase()) continue;
    const metrics = subdivisionMetrics(feature.geometry);
    if (!metrics || metrics.area_sqm <= 0) continue;
    const labelFeature = labelsBySub.get(sub.toUpperCase());
    const properties = {
      ...feature.properties,
      sub,
      label: `${parcel.survey_no}/${sub}`,
      surveyKey: key,
      lgd: String(parcel.lgd),
      survey_no: baseSurvey,
      area_sqm:
        Number.isFinite(feature.properties?.area_sqm) && feature.properties.area_sqm > 0
          ? feature.properties.area_sqm
          : metrics.area_sqm,
      centroid:
        Array.isArray(feature.properties?.centroid) &&
        feature.properties.centroid.length === 2 &&
        feature.properties.centroid.every(Number.isFinite)
          ? feature.properties.centroid
          : metrics.centroid,
      bbox:
        Array.isArray(feature.properties?.bbox) &&
        feature.properties.bbox.length === 4 &&
        feature.properties.bbox.every(Number.isFinite)
          ? feature.properties.bbox
          : metrics.bbox,
    };
    polygons.push({ ...feature, type: "Feature", properties });
    const labelCoordinates = labelFeature?.geometry?.coordinates;
    const hasValidLabelPoint =
      labelFeature?.geometry?.type === "Point" &&
      Array.isArray(labelCoordinates) &&
      labelCoordinates.length >= 2 &&
      labelCoordinates.slice(0, 2).every(Number.isFinite) &&
      pointInSubdivision(labelCoordinates, feature.geometry);
    labelsBySub.set(sub.toUpperCase(), {
      ...(hasValidLabelPoint ? labelFeature : {}),
      type: "Feature",
      properties,
      geometry: {
        type: "Point",
        coordinates: hasValidLabelPoint ? labelCoordinates : [metrics.centroid[1], metrics.centroid[0]],
      },
    });
  }
  return {
    polygons,
    labels: polygons.flatMap((f) => {
      const label = labelsBySub.get(f.properties.sub.toUpperCase());
      return label ? [{ ...label, type: "Feature" }] : [];
    }),
  };
}

function remember(key, value) {
  loaded.delete(key);
  loaded.set(key, value);
  while (loaded.size > MAX_CACHED_SURVEYS) loaded.delete(loaded.keys().next().value);
}

export function allSubdivisionFeatures() {
  return [...loaded.values()].flatMap((value) => value.polygons);
}

export function allSubdivisionLabels() {
  return [...loaded.values()].flatMap((value) => value.labels);
}

export function cachedSubdivision(survey, sub) {
  const value = loaded.get(survey);
  return value?.polygons.find((feature) => sameSub(feature.properties.sub, sub)) || null;
}

function saveSubdivisionCodes(parcel, polygons) {
  if (!parcel) return;
  const codes = polygons.map((feature) => feature.properties.sub);
  const current = useStore.getState().getFacts(parcel).subdivision_codes || [];
  if (codes.length !== current.length || codes.some((code, index) => code !== current[index]))
    useStore.getState().setFact(parcel, "subdivision_codes", codes);
}

function setRateLimited(retryAfterSeconds) {
  const seconds = Number(retryAfterSeconds);
  rateLimitedUntil = Date.now() + (Number.isFinite(seconds) && seconds > 0 ? seconds * 1000 : RATE_LIMIT_BACKOFF_MS);
}

export async function loadSurveySubdivisions(parcel, { force = false } = {}) {
  if (!parcel?.rev_codes?.district || !parcel?.rev_codes?.taluk || !parcel?.rev_codes?.village || !parcel?.survey_no) {
    return { status: "empty", count: 0 };
  }
  if (String(parcel.lgd || "").startsWith("TN02")) return { status: "empty", count: 0 };

  const key = surveyKey(parcel);
  if (useStore.getState().tngis.loggedIn) needLoginUntil.clear();
  if (rateLimitedUntil > Date.now()) return { status: "rate_limited" };
  const existing = loaded.get(key);
  if (existing) {
    loaded.delete(key);
    loaded.set(key, existing);
    saveSubdivisionCodes(parcel, existing.polygons);
    return existing;
  }
  if (!force && (emptyUntil.get(key) || 0) > Date.now()) return { status: "empty", count: 0 };
  if ((needLoginUntil.get(key) || 0) > Date.now()) return { status: "need_login" };
  if (inFlight.has(key)) return inFlight.get(key);

  const request = DS.surveySubdivisions(parcel)
    .then((result) => {
      if (result.status !== "success") {
        if (result.status === "empty") emptyUntil.set(key, Date.now() + EMPTY_TTL_MS);
        if (result.status === "need_login") {
          needLoginUntil.set(key, Date.now() + EMPTY_TTL_MS);
          useStore.getState().setTngis({ loggedIn: false });
        }
        if (result.status === "rate_limited") setRateLimited(result.retry_after_seconds);
        return result;
      }
      const normalized = normalizeSubdivisionFeatures(result, parcel);
      if (!normalized.polygons.length) {
        emptyUntil.set(key, Date.now() + EMPTY_TTL_MS);
        saveSubdivisionCodes(parcel, []);
        return { status: "empty", count: 0 };
      }
      const stored = { status: "success", count: normalized.polygons.length, ...normalized };
      emptyUntil.delete(key);
      needLoginUntil.delete(key);
      remember(key, stored);
      saveSubdivisionCodes(parcel, stored.polygons);
      return stored;
    })
    .catch((error) => {
      if (error?.status === 429) setRateLimited(error.retry_after_seconds);
      throw error;
    })
    .finally(() => inFlight.delete(key));
  inFlight.set(key, request);
  return request;
}

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function featureCenter(feature) {
  const points = positions(feature?.geometry?.coordinates);
  if (!points.length) return null;
  const bounds = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [lon, lat] of points) {
    bounds[0] = Math.min(bounds[0], lon);
    bounds[1] = Math.min(bounds[1], lat);
    bounds[2] = Math.max(bounds[2], lon);
    bounds[3] = Math.max(bounds[3], lat);
  }
  return [
    (bounds[0] + bounds[2]) / 2,
    (bounds[1] + bounds[3]) / 2,
  ];
}

function pointOnSegment(point, a, b) {
  const cross = (point[1] - a[1]) * (b[0] - a[0]) - (point[0] - a[0]) * (b[1] - a[1]);
  if (Math.abs(cross) > 1e-10) return false;
  return (
    point[0] >= Math.min(a[0], b[0]) - 1e-10 &&
    point[0] <= Math.max(a[0], b[0]) + 1e-10 &&
    point[1] >= Math.min(a[1], b[1]) - 1e-10 &&
    point[1] <= Math.max(a[1], b[1]) + 1e-10
  );
}

function pointInRing(point, ring) {
  if (!Array.isArray(ring) || ring.length < 4) return false;
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[j];
    const b = ring[i];
    if (pointOnSegment(point, a, b)) return true;
    if ((a[1] > point[1]) !== (b[1] > point[1]) && point[0] < ((b[0] - a[0]) * (point[1] - a[1])) / (b[1] - a[1]) + a[0])
      inside = !inside;
  }
  return inside;
}

export function pointInSubdivision(point, geometry) {
  const polygons = geometry?.type === "Polygon" ? [geometry.coordinates] : geometry?.coordinates;
  if (!Array.isArray(polygons)) return false;
  return polygons.some((polygon) => {
    if (!Array.isArray(polygon) || !pointInRing(point, polygon[0])) return false;
    return !polygon.slice(1).some((hole) => pointInRing(point, hole));
  });
}

export function subdivisionAtPoint(point) {
  return (
    allSubdivisionFeatures()
      .filter((feature) => {
        const [minX, minY, maxX, maxY] = feature.properties.bbox || [];
        return (
          Number.isFinite(minX) &&
          point[0] >= minX &&
          point[0] <= maxX &&
          point[1] >= minY &&
          point[1] <= maxY &&
          pointInSubdivision(point, feature.geometry)
        );
      })
      .sort((a, b) => a.properties.area_sqm - b.properties.area_sqm)[0] || null
  );
}

/** Load visible surveys in center-first batches; stale views and TNGIS back-pressure stop the queue. */
export async function loadViewportSubdivisions(map, stale, onUpdate = () => {}) {
  if (!map || map.getZoom() < SUBDIVISION_ZOOM || !useStore.getState().layerOn.survey) return;
  if (rateLimitedUntil > Date.now()) {
    useStore.getState().setHint("TNGIS request limit reached. Subdivision loading will retry after the cooldown.");
    return;
  }
  const candidates = [];
  const seen = new Set();
  const center = map.getCenter();
  const distanceToCenter = (point) =>
    point && Number.isFinite(point[0]) && Number.isFinite(point[1])
      ? Math.hypot((point[0] - center.lng) * Math.cos((center.lat * Math.PI) / 180), point[1] - center.lat)
      : Infinity;
  const selected = useStore.getState().parcel;
  if (selected && !selected.snapshotGroup) {
    const key = surveyKey(selected);
    seen.add(key);
    candidates.push({
      key,
      parcel: selected,
      distance: distanceToCenter([selected.centroid?.[1], selected.centroid?.[0]]),
    });
  }
  if (!map.getLayer("survey-line")) return;
  for (const feature of map.queryRenderedFeatures({ layers: ["survey-line"] })) {
    const village = feature.properties?.v;
    const survey = feature.properties?.s;
    if (!village || !survey) continue;
    const key = `${village}/${String(survey).split("/")[0]}`;
    if (seen.has(key) || loaded.has(key) || (emptyUntil.get(key) || 0) > Date.now()) continue;
    seen.add(key);
    candidates.push({
      key,
      village: String(village),
      survey: String(survey),
      distance: distanceToCenter(featureCenter(feature)),
    });
  }
  candidates.sort((a, b) => a.distance - b.distance);
  const queue = candidates.slice(0, MAX_VIEW_SURVEYS);

  for (let start = 0; start < queue.length; start += VIEW_BATCH_SIZE) {
    const slice = queue.slice(start, start + VIEW_BATCH_SIZE);
    // Resolve all parcel lookups for this batch in parallel instead of one by one.
    const parcels = await Promise.all(
      slice.map((c) => (c.parcel ? Promise.resolve(c.parcel) : DS.findParcel(c.village, c.survey).catch(() => null))),
    );
    if (stale()) return;
    let didNetwork = false;
    for (const parcel of parcels) {
      if (stale()) return;
      if (!parcel) continue;
      const key = surveyKey(parcel);
      const wasCached = loaded.has(key);
      const result = await loadSurveySubdivisions(parcel).catch((error) => {
        if (error?.status === 429) setRateLimited(error.retry_after_seconds);
        return { status: error?.status === 429 ? "rate_limited" : "error" };
      });
      if (!wasCached) didNetwork = true;
      if (stale()) return;
      onUpdate(parcel, result);
      if (result.status === "need_login") {
        useStore.getState().setHint("Sign in to TNGIS to load subdivision boundaries that are not already cached.");
        return;
      }
      if (result.status === "not_ready") {
        useStore.getState().setHint("The TNGIS GI Viewer map is not ready yet. Subdivision loading will retry.");
        return;
      }
      if (result.status === "rate_limited") {
        setRateLimited(result.retry_after_seconds);
        useStore.getState().setHint("TNGIS request limit reached. Subdivision loading will retry after the cooldown.");
        return;
      }
    }
    if (didNetwork && start + VIEW_BATCH_SIZE < queue.length) await delay(BATCH_PAUSE_MS);
  }
}

export function clearSubdivisionCache() {
  loaded.clear();
  emptyUntil.clear();
  needLoginUntil.clear();
  inFlight.clear();
  rateLimitedUntil = 0;
}
