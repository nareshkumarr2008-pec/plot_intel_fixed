// State machine of the EC dialog: mode selection (ask / auto / manual), lifetime, facts, location lookup, search and links.
import { useEffect, useRef, useState } from "react";
import { useStore } from "../../store/useStore.js";
import { useDocStatus } from "../Modal.jsx";
import { useLifetime } from "../useLifetime.js";
import { useEcFacts } from "./useEcFacts.js";
import { useEcFinish } from "./useEcFinish.js";
import { useEcLocation } from "./useEcLocation.js";
import { useEcOtherOffices } from "./useEcOtherOffices.js";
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
  const officesRef = useRef(null);
  // after an EC: look for the village's other offices first; when there are some, the run waits for the user to
  // search them (or skip), and their search finishes it
  const afterEc = async () => {
    const found = await officesRef.current.lookup();
    if (!mounted.current) return;
    if (found.length) return st.info(`The village is also on the list of ${found.map((o) => o.sro).join(" and ")}: search it below.`);
    finishForReport();
  };
  const search = useEcSearch({
    ...{ p, st, mounted, later, target, putFacts, chosen: loc.chosen, others },
    finishForReport: () => afterEc(),
    onStart: () => officesRef.current?.reset(),
  });
  searchRef.current = search;
  const offices = useEcOtherOffices({ st, mounted, chosen: loc.chosen, search, finishForReport });
  officesRef.current = offices;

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

  return { mode, st, loc, search, offices, skip, goUpload };
}
