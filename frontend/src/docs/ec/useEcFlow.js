// State machine of the EC dialog: mode selection (ask / auto / manual), lifetime, facts, location lookup, search and links.
import { useEffect, useRef, useState } from "react";
import { useStore } from "../../store/useStore.js";
import { useDocStatus } from "../Modal.jsx";
import { useLifetime } from "../useLifetime.js";
import { useEcFacts } from "./useEcFacts.js";
import { useEcFinish } from "./useEcFinish.js";
import { useEcLocation } from "./useEcLocation.js";
import { useEcSearch } from "./useEcSearch.js";

export function useEcFlow({ p, forReport, parcel: parcelProp, facts: factsProp, onFacts, others }) {
  const st = useDocStatus();
  const hasParcel = !!p?.village;
  const [mode, setMode] = useState(hasParcel ? "auto" : "manual");
  const { mounted, later } = useLifetime();
  const { target, putFacts, reportOpts } = useEcFacts({ p, parcelProp, factsProp, onFacts });
  const { finishForReport, skip } = useEcFinish({ forReport, target, st, mounted, later, reportOpts });
  const searchRef = useRef(null);
  const loc = useEcLocation({
    p,
    st,
    mounted,
    onManualPick: () => {
      searchRef.current?.resetSearch();
    },
  });
  const search = useEcSearch({ p, st, mounted, later, target, putFacts, finishForReport, chosen: loc.chosen, others });
  searchRef.current = search;

  const runAuto = async () => {
    setMode("auto");
    const { found, picks, altsCount } = await loc.locate();
    if (!mounted.current) return;
    // Only auto-fetch captcha in the sequential Land Report wizard;
    // otherwise leave office, dates, survey & sub-division ready for the user to review/edit first.
    if (forReport && (found || (picks?.v && !altsCount)) && search.sv.trim()) {
      search.startSearch(picks || {});
    }
  };

  // On open: pre-fill Zone/District/SRO/Village whenever a parcel is loaded; otherwise load Zone dropdowns.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (hasParcel) runAuto();
    else loc.initHierarchy();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const goUpload = () => {
    useStore.getState().closeDialog({ byUser: true });
    useStore.getState().openDialog("upload", {});
  };

  return { mode, st, loc, search, skip, goUpload };
}
