import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { br } from "./ui/br.jsx";
import { s } from "./ui/s.js";

export function PowerBody({ p }) {
  const P_ = p.power;
  if (!P_ || P_.status === "not_loaded")
    return (
      <NotChecked
        what={
          "HT power lines – the power line map is not loaded on this server (tools/build_osm_layers.py)" +
          (p.geometry ? "" : "; this plot is not on the map")
        }
      />
    );
  const nm = (x) => `${x.kv ? x.kv + " kV " : ""}${s(x.kind)}${x.name ? " – " + s(x.name) : ""}`;
  return (
    <>
      {P_.status === "crosses" ? (
        <div className="alert bad">
          <b>An HT power line passes over the plot.</b> No building under the line or inside its safety corridor.
        </div>
      ) : null}
      <Kv
        rows={[
          [
            "Over the plot",
            (P_.crosses || []).length ? br(P_.crosses.map((x) => `${nm(x)}: about ${x.length_m} m`)) : "None",
          ],
          ["Towers on the plot", P_.towers_on_plot ? String(P_.towers_on_plot) : "None"],
          [
            "Inside safety corridor",
            (P_.corridor || []).length
              ? br(P_.corridor.map((x) => `${nm(x)}: ${x.distance_m} m (corridor ~${x.corridor_m} m each side)`))
              : "None",
          ],
          [
            `Within ${P_.look_m} m`,
            (P_.near || []).length ? br(P_.near.map((x) => `${nm(x)}: ${x.distance_m} m`)) : "None",
          ],
        ]}
      />
      <Src>
        {`Source: ${s(P_.source)}. Corridor widths are typical values by voltage; smaller 11 kV lines are often not mapped. Confirm with TANGEDCO / TANTRANSCO and on site.`}
      </Src>
    </>
  );
}
