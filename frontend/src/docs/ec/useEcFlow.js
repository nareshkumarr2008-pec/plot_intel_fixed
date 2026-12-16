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
  const [mode, setMode] = useState(forReport ? "auto" : "ask");
  const { mounted, later } = useLifetime();
  const { target, putFacts, reportOpts } = useEcFacts({ p, parcelProp, factsProp, onFacts });
  const { finishForReport, skip } = useEcFinish({ forReport, target, st, mounted, later, reportOpts });
  const searchRef = useRef(null);
  const loc = useEcLocation({
    p,
    st,
    mounted,
    onManualPick: () => {
      setMode((m) => (m === "ask" ? "manual" : m));
      searchRef.current?.resetSearch();
    },
  });
  const search = useEcSearch({ p, st, mounted, later, target, putFacts, finishForReport, chosen: loc.chosen, others });
  searchRef.current = search;

  const runAuto = async () => {
    setMode("auto");
    const { found, picks, altsCount } = await loc.locate();
    if (!mounted.current) return;
    if ((found || (picks?.v && !altsCount)) && search.sv.trim()) search.startSearch(picks || {});
  };

  const chooseAuto = () => runAuto();
  const chooseManual = () => {
    setMode("manual");
    loc.resetToManual();
    search.resetSearch();
    if (!loc.H.length) loc.initHierarchy();
  };

  // On open: forReport runs auto-detect immediately; normal open asks Auto vs Manual while loading zones in background.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in development
    started.current = true;
    if (forReport) runAuto();
    else loc.initHierarchy();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const goUpload = () => {
    useStore.getState().closeDialog({ byUser: true });
    useStore.getState().openDialog("upload", {});
  };

  return { mode, chooseAuto, chooseManual, st, loc, search, skip, goUpload };
}
