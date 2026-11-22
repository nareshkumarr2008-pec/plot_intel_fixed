import { kmTxt, NEAR_ORDER } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { br } from "./ui/br.jsx";
import { s } from "./ui/s.js";

export function NearbyBody({ p }) {
  const N = p.nearby;
  if (!N || N.status === "not_loaded")
    return (
      <NotChecked what="nearby places – the OpenStreetMap layer is not loaded on this server (tools/build_osm_layers.py nearby)" />
    );
  const rows = NEAR_ORDER.filter((c) => N.places[c]).map((c) => [
    s(N.places[c].label),
    br(N.places[c].items.map((i) => `${kmTxt(i.km)}${i.name ? " · " + i.name : ""}`)),
  ]);
  return (
    <>
      <Kv rows={rows.length ? rows : [["Nearby", "Nothing mapped within the search radius"]]} />
      <Src>
        {`Source: ${s(N.source)}. Straight-line distances, not road distances; OpenStreetMap can miss small or new places.`}
      </Src>
    </>
  );
}
