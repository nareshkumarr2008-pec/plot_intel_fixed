// Jump to a plot by village code + survey number: fetch it, fly the map there and open the plot panel.
// Used by the search box, the "adjoining surveys" links and the Upload dialog.
import { DS } from "../lib/dataSource.js";
import { useStore } from "../store/useStore.js";

/** @returns the ParcelInfo, or null when the survey is not in that village */
export async function goTo(village, survey) {
  const s = useStore.getState();
  const p = await DS.findParcel(village, survey);
  if (!p) {
    s.setHint(`Survey ${survey} not found in this village`);
    return null;
  }
  const [lat, lng] = p.centroid; // centroid is [lat, lng]
  s.mapApi?.flyTo({ center: [lng, lat], zoom: 17.5 });
  s.selectParcel(p, lng, lat);
  return p;
}
