// Helpers for Railway station and Bus stand connectivity lookups and panel tile summaries.
import { enc } from "../lib/api.js";
import { TONE } from "../lib/status.js";

/** Extract [lat, lng] from clicked pin or parcel centroid. */
export function parcelCoords(parcel, pin) {
  if (pin?.lat != null && pin?.lng != null) return { lat: pin.lat, lng: pin.lng };
  const c = parcel?.centroid;
  if (Array.isArray(c) && c.length >= 2) return { lat: c[0], lng: c[1] };
  return null;
}

/** Build the GET URL for railway or bus connectivity lookup. */
export function transitUrl(mode, parcel, pin) {
  const pt = parcelCoords(parcel, pin);
  if (!pt) return null;
  if (mode === "bus") return `/api/nearby-bus?lat=${enc(pt.lat)}&lng=${enc(pt.lng)}`;
  return `/api/nearby-railway?lat=${enc(pt.lat)}&lng=${enc(pt.lng)}&district=${enc(parcel?.district || "")}`;
}

export function fmtKm(km) {
  if (km == null || !Number.isFinite(Number(km))) return "—";
  const n = Number(km);
  return n < 1 ? `${Math.round(n * 1000)} m` : `${n.toFixed(2)} km`;
}

export function railwayStationTile(F) {
  const r = F?.railwayStation;
  if (!r) return { tone: "", text: "Railway station" };
  if (r.track?.is_too_close) return { tone: TONE.confirm, text: `Track: ${fmtKm(r.track.distance_km)}` };
  if (r.station) return { tone: TONE.clear, text: `Railway: ${fmtKm(r.station.distance_km)}` };
  return { tone: TONE.clear, text: "Railway checked" };
}

export function busStandTile(F) {
  const r = F?.busStand;
  if (!r) return { tone: "", text: "Bus stand" };
  const target = r.bus_stand || r.bus_stop;
  return target ? { tone: TONE.clear, text: `Bus: ${fmtKm(target.distance_km)}` } : { tone: TONE.clear, text: "Bus checked" };
}
