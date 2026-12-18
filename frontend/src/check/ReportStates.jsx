// The report screen's other states: loading, not found, site down, and the offline bar.
import { useEffect, useState } from "react";
import { openMapPage } from "../lib/route.js";

export function Loading() {
  return (
    <section className="rs-state" aria-busy="true">
      <p className="rs-state-title" role="status">
        Reading the map records…
      </p>
      <div className="rs-skeleton" aria-hidden="true">
        <span />
        <span />
        <span />
        <span />
      </div>
    </section>
  );
}

export function NotFound({ survey }) {
  return (
    <section className="rs-state" role="alert">
      <h1 className="rs-state-title">Survey {survey} is not on the 2024 survey map of this village.</h1>
      <p>Check the number on the Patta or the sale deed. A new sub-division may not be drawn on the map yet.</p>
      <div className="rs-actions">
        <button type="button" className="rs-btn rs-btn-blue" onClick={openMapPage}>
          Find it on the map
        </button>
        <a className="rs-btn" href="#">
          Search again
        </a>
      </div>
    </section>
  );
}

export function SiteDown({ onRetry }) {
  return (
    <section className="rs-state" role="alert">
      <h1 className="rs-state-title">The map server is not answering.</h1>
      <p>Records you fetched before are kept on this phone or computer. Try again in a minute.</p>
      <div className="rs-actions">
        <button type="button" className="rs-btn rs-btn-blue" onClick={onRetry}>
          Try again
        </button>
      </div>
    </section>
  );
}

/** true while the browser says it is online */
export function useOnline() {
  const [on, setOn] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine !== false));
  useEffect(() => {
    const up = () => setOn(true);
    const down = () => setOn(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);
  return on;
}

export function OfflineBar() {
  const online = useOnline();
  if (online) return null;
  return (
    <p className="rs-offline" role="status">
      You're offline. Results so far are kept.
    </p>
  );
}
