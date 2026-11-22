// "Layers and tools": basemap chips + layer checkboxes (state in the store, applied by <MapView>).
import { BASEMAPS } from "../map/layers.js";
import { useStore } from "../store/useStore.js";

const LAYERS = [
  ["village", "Village boundary", { background: "#c6ff00" }],
  ["survey", "Survey boundary", { background: "#ff1493" }],
  ["roads", "Road widening (NH 60 m corridor)", { background: "#ff6d00", height: 8, opacity: 0.6 }],
  [
    "tasmac",
    "TASMAC shops (zoom in)",
    { background: "#7b1fa2", width: 10, height: 10, borderRadius: "50%", margin: "0 4px" },
  ],
  ["labels", "Survey numbers / village names", { background: "#ff6d00" }],
];

export default function ToolsPanel() {
  const basemap = useStore((s) => s.basemap);
  const layerOn = useStore((s) => s.layerOn);
  const { setBasemap, setLayerOn } = useStore.getState();
  return (
    <div id="tools">
      <h3>
        Layers and <em>tools</em>
      </h3>
      <div className="sec">Basemaps</div>
      <div className="chips" id="basemaps">
        {Object.keys(BASEMAPS).map((n) => (
          <span key={n} className={"chip" + (n === basemap ? " on" : "")} data-name={n} onClick={() => setBasemap(n)}>
            {n}
          </span>
        ))}
      </div>
      <div className="sec">Layers</div>
      {LAYERS.map(([key, label, sw]) => (
        <label className="l" key={key}>
          <input
            type="checkbox"
            data-layer={key}
            checked={layerOn[key]}
            onChange={(e) => setLayerOn(key, e.target.checked)}
          />
          <span className="sw" style={sw}></span>
          {label}
        </label>
      ))}
    </div>
  );
}
