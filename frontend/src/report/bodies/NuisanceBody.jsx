import { kmTxt } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { s } from "./ui/s.js";

export function NuisanceBody({ p }) {
  const N = p.nearby;
  if (!N || N.status === "not_loaded")
    return <NotChecked what="landfills and industrial areas – the OpenStreetMap layer is not loaded" />;
  const W = N.warnings || [];
  const lf = N.places.landfill?.items?.[0],
    ind = N.places.industrial?.items?.[0];
  return (
    <>
      {W.length ? (
        <div className="alert bad">
          <b>
            {W.map((w) => `${s(w.label)} ${w.inside ? "touches the plot" : kmTxt(w.m / 1000) + " away"}`).join("; ")}.
          </b>{" "}
          Expect smell, dust, traffic or noise; check on site.
        </div>
      ) : null}
      <Kv
        rows={[
          [
            "Nearest landfill / dump yard",
            lf ? `${kmTxt(lf.km)}${lf.name ? " · " + lf.name : ""}` : "None within 3 km",
          ],
          [
            "Nearest industrial area",
            ind ? `${kmTxt(ind.km)}${ind.name ? " · " + ind.name : ""}` : "None within 2 km",
          ],
        ]}
      />
      <Src>
        {`Source: ${s(N.source)}. A mapped industrial area is not a measure of pollution – check TNPCB for specific industries.`}
      </Src>
    </>
  );
}
