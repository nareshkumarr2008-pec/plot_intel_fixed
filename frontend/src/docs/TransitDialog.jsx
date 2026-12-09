// Nearest Railway station / track / Chennai Metro or Bus stand / Bus stop dialog. Props: mode ("railway" | "bus").
import { useCallback, useEffect, useRef, useState } from "react";
import { getJSON } from "../lib/api.js";
import { fmtWhen } from "../lib/format.js";
import { TONE } from "../lib/status.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine } from "./shared.jsx";
import { useLifetime } from "./useLifetime.js";
import { fmtKm, transitUrl } from "./transitLogic.js";

function SummaryRow({ label, primary, secondary, tone }) {
  return (
    <div className={`loanbox ${tone || ""}`.trim()}>
      <div className="row" style={{ justifyContent: "space-between", gap: 12 }}>
        <b>{label}</b>
        {secondary ? <span style={{ fontWeight: 600 }}>{secondary}</span> : null}
      </div>
      {primary ? <div className="muted" style={{ marginTop: 4 }}>{primary}</div> : null}
    </div>
  );
}

export default function TransitDialog({ mode = "railway" }) {
  const isBus = mode === "bus";
  const factKey = isBus ? "busStand" : "railwayStation";
  const [p] = useState(() => useStore.getState().parcel);
  const st = useDocStatus();
  const [result, setResult] = useState(() => (p ? useStore.getState().getFacts(p)[factKey] || null : null));
  const { mounted } = useLifetime();
  const started = useRef(false);

  const load = useCallback(async () => {
    const s = useStore.getState();
    const cur = s.parcel;
    const url = transitUrl(mode, cur, s.pin);
    if (!url) {
      st.err("No coordinates available for this plot.");
      return;
    }
    st.busy(isBus ? "Finding the nearest bus stand and bus stop…" : "Finding the nearest railway station, track and metro…");
    try {
      const r = await getJSON(url);
      useStore.getState().setFact(cur, factKey, { when: new Date().toISOString(), ...r });
      if (!mounted.current) return;
      setResult(r);
      st.ok(`${isBus ? "Bus stand & stop" : "Railway connectivity"} lookup complete · ${fmtWhen()}`);
    } catch (e) {
      if (mounted.current) st.err(e.message || "Could not load nearby transport data.");
    }
  }, [factKey, isBus, mode, mounted, st]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    if (!p) {
      useStore.getState().closeDialog();
      return;
    }
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!p) return null;

  return (
    <Modal title={isBus ? "Nearest bus stand & bus stop" : "Railway station & track proximity"} busy={st.isBusy}>
      <ParcelLine p={p} />
      <p className="dnote">
        {isBus
          ? "Finds the closest main bus stand and local bus stop from the Tamil Nadu bus dataset (straight-line distance)."
          : "Finds the closest railway station, railway track segment (500 m warning band), and Chennai Metro station (within Chennai)."}
      </p>

      <div className="drow">
        <button type="button" className="dbtn" onClick={load}>
          Refresh
        </button>
      </div>

      <DocStatus status={st} />

      {result && !isBus ? (
        <div className="dresults">
          <SummaryRow
            label="Nearest railway station"
            primary={result.station ? result.station.name : "No mapped railway station found"}
            secondary={result.station ? fmtKm(result.station.distance_km) : "—"}
          />
          <SummaryRow
            label="Nearest railway track"
            primary={
              result.track
                ? result.track.is_too_close
                  ? "Within 500 m of a mapped railway track — confirm boundary and railway NOC requirements"
                  : "Outside the 500 m track proximity band"
                : "No railway track geometry available"
            }
            secondary={result.track ? fmtKm(result.track.distance_km) : "—"}
            tone={result.track?.is_too_close ? TONE.confirm : ""}
          />
          <SummaryRow
            label="Nearest Chennai Metro station"
            primary={
              result.in_chennai
                ? result.metro
                  ? result.metro.name
                  : "No Metro station found"
                : "Outside Chennai district / Metro coverage area"
            }
            secondary={result.in_chennai && result.metro ? fmtKm(result.metro.distance_km) : "N/A"}
          />
        </div>
      ) : null}

      {result && isBus ? (
        <div className="dresults">
          <SummaryRow
            label="Nearest main bus stand"
            primary={result.bus_stand ? result.bus_stand.name : "No main bus stand found in dataset"}
            secondary={result.bus_stand ? fmtKm(result.bus_stand.distance_km) : "—"}
          />
          <SummaryRow
            label="Nearest bus stop"
            primary={result.bus_stop ? result.bus_stop.name : "No bus stop found in dataset"}
            secondary={result.bus_stop ? fmtKm(result.bus_stop.distance_km) : "—"}
          />
        </div>
      ) : null}
    </Modal>
  );
}
