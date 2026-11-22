import { PropertyOnMap } from "./PropertyOnMap.jsx";
import { PropertyOffMap } from "./PropertyOffMap.jsx";

export function PropertyCard({ p, f, onMap }) {
  return onMap ? <PropertyOnMap p={p} f={f} /> : <PropertyOffMap p={p} />;
}
