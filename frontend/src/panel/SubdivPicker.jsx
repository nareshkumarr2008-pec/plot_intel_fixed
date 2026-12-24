// Select the parent survey or a record sub-division with an exact TNGIS polygon when one is available.
import { useEffect, useRef, useState } from "react";
import { useFacts, useStore } from "../store/useStore.js";
import { checkEservices } from "../components/surveyNotice.js";
import { SNAPSHOT_DATE } from "../lib/dataSource.js";
import { chooseAllSubdivisions, forgetSub, rememberSub, sameSub } from "../lib/subdiv.js";
import { ENTRY_HINT, isSub, normaliseSub, pickerNote } from "./subdivPick.js";
import { cachedSubdivision, loadSurveySubdivisions, subdivisionMetrics, surveyKey } from "../map/subdivisionShapes.js";

function fitToFeature(feature) {
  const bounds = feature.properties.bbox;
  if (!Array.isArray(bounds) || bounds.length !== 4) return;
  const mapApi = useStore.getState().mapApi;
  const width = mapApi?.width?.() || 800;
  mapApi?.fitBounds(
    [
      [bounds[0], bounds[1]],
      [bounds[2], bounds[3]],
    ],
    { padding: { top: 48, right: 48, bottom: 48, left: Math.min(480, Math.max(30, width * 0.6)) }, maxZoom: 19, duration: 500 },
  );
}

function fitParent(p) {
  const state = useStore.getState();
  const mapApi = state.mapApi;
  if (!mapApi) return;
  const width = mapApi.width?.() || 800;
  const padding = { top: 48, right: 48, bottom: 48, left: Math.min(480, Math.max(30, width * 0.6)) };
  if (state.group.length > 1) {
    const points = state.group.filter((q) => q.centroid).map((q) => [q.centroid[1], q.centroid[0]]);
    if (points.length) mapApi.fitPoints(points, { padding, maxZoom: 17.5, duration: 500 });
    return;
  }
  const bounds = subdivisionMetrics(p.geometry)?.bbox;
  if (bounds) {
    mapApi.fitBounds(
      [
        [bounds[0], bounds[1]],
        [bounds[2], bounds[3]],
      ],
      { padding, maxZoom: 17.5, duration: 500 },
    );
  } else if (p.centroid) {
    mapApi.flyTo({ center: [p.centroid[1], p.centroid[0]], zoom: 17.5 });
  }
}

export default function SubdivPicker({ p }) {
  const facts = useFacts(p);
  const used = facts.subdiv_choice === "All" ? "" : facts.subdiv_used || p.subdiv || "";
  const selected = facts.subdiv_choice === "All" ? "All" : used || "All";
  const geometryCodes = facts.subdivision_codes || [];
  const [live, setLive] = useState(null);
  const [draft, setDraft] = useState("");
  const [err, setErr] = useState("");
  const asked = useRef(0);
  const selectionRequest = useRef(0);

  useEffect(() => {
    asked.current++;
    selectionRequest.current++;
    setLive(null);
    setDraft("");
    setErr("");
  }, [p.id]);

  const list = async () => {
    const mine = ++asked.current;
    setLive({ state: "loading" });
    const r = await checkEservices(p.rev_codes, p.survey_no);
    if (mine === asked.current) {
      setLive(r);
      if (r.state === "ok") useStore.getState().setFact(p, "subdivision_records", r.subdivisions || []);
    }
  };

  const all = () => {
    selectionRequest.current++;
    chooseAllSubdivisions(p);
    fitParent(p);
  };

  const reset = () => {
    selectionRequest.current++;
    forgetSub(p);
  };

  const choose = async (value) => {
    if (value === "All") return all();
    const code = normaliseSub(value);
    if (!isSub(code)) return;
    const mine = ++selectionRequest.current;
    rememberSub(p, code);
    const version = useStore.getState().getFacts(p).subdiv_selection_version;
    const isCurrent = () =>
      mine === selectionRequest.current && useStore.getState().getFacts(p).subdiv_selection_version === version;
    useStore.getState().setFact(p, { subdiv_choice: code, subdiv_geom: undefined, subdivision_message: "" });

    let response = { status: "success" };
    try {
      let feature = cachedSubdivision(surveyKey(p), code);
      if (!feature) {
        response = await loadSurveySubdivisions(p, { force: true });
        if (!isCurrent()) return;
        feature = cachedSubdivision(surveyKey(p), code);
      }
      if (!isCurrent()) return;
      if (!feature) {
        const message =
          response.status === "need_login"
            ? "Sign in to TNGIS GI Viewer to check this subdivision's spatial boundary."
            : response.status === "rate_limited"
              ? "TNGIS is limiting geometry requests. No exact boundary was verified; try again later."
              : response.status === "not_ready"
                ? "The TNGIS GI Viewer map is not ready yet. Subdivision geometry will be retried."
                : response.status === "error"
                  ? "The TNGIS geometry request failed. No individual boundary is shown."
              : response.status === "empty" || response.status === "success"
                ? `No exact spatial boundary returned by TNGIS GI Viewer for ${p.survey_no}/${code}.`
                : "TNGIS did not return valid subdivision geometry. No individual boundary is shown.";
        useStore.getState().setFact(p, { subdiv_geom: undefined, subdivision_message: message });
        return;
      }
      useStore.getState().setFact(p, {
        subdiv_used: code,
        subdiv_choice: code,
        subdiv_geom: {
          sub: feature.properties.sub,
          geometry: feature.geometry,
          centroid: feature.properties.centroid,
          area_sqm: feature.properties.area_sqm,
          bbox: feature.properties.bbox,
        },
        subdivision_message: "",
      });
      fitToFeature(feature);
    } catch (error) {
      if (!isCurrent()) return;
      useStore.getState().setFact(p, {
        subdiv_geom: undefined,
        subdivision_message: `Could not load exact subdivision geometry: ${error.message}`,
      });
    }
  };

  const enter = (e) => {
    e.preventDefault();
    const value = normaliseSub(draft);
    if (!isSub(value)) return setErr(ENTRY_HINT);
    setErr("");
    setDraft("");
    choose(value);
  };

  const listed = [];
  for (const value of live?.state === "ok" ? live.subdivisions || [] : []) {
    const code = normaliseSub(value);
    if (isSub(code) && !listed.some((existing) => sameSub(existing, code))) listed.push(code);
  }
  const options = [];
  for (const code of [...geometryCodes, ...listed, p.subdiv]) {
    const normalized = normaliseSub(code);
    if (isSub(normalized) && !options.some((existing) => sameSub(existing, normalized))) options.push(normalized);
  }
  const changed = facts.subdiv_choice === "All" ? !!p.subdiv : used && !sameSub(used, p.subdiv);
  const note = pickerNote(p.survey_no, used, live);
  const exactGeometry = facts.subdiv_geom && sameSub(facts.subdiv_geom.sub, used);
  const total = listed.length || geometryCodes.length;

  return (
    <div className="row sd" id="subdivPicker">
      <div className="sd-inline">
        <b>Survey number</b>
        <span className="sd-survey">{p.survey_no} /</span>
        <select
          aria-label="Subdivision"
          value={selected}
          onChange={(event) => choose(event.target.value)}
        >
          <option value="All">All</option>
          {options.map((code) => (
            <option value={code} key={code}>
              {code}
            </option>
          ))}
          {selected !== "All" && !options.some((code) => sameSub(code, selected)) && (
            <option value={selected}>{selected}</option>
          )}
        </select>
        <span className="sd-record-label">for records</span>
      </div>
      {changed && (
        <button type="button" className="sd-reset" onClick={reset}>
          Use map value{p.subdiv ? ` (${p.subdiv})` : ""}
        </button>
      )}
      <p className="sd-help">
        Property checks and records use the selected sub-division; All requests the parent survey.
        {changed ? ` The map snapshot shows ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""} (${SNAPSHOT_DATE}).` : ""}
      </p>
      <div className="sd-boundary-count" aria-live="polite">
        {geometryCodes.length
          ? `${geometryCodes.length}${total > geometryCodes.length ? ` of ${total}` : ""} subdivision outlines on map`
          : "No subdivision outlines loaded yet"}
        {exactGeometry ? ` · ${used} selected` : ""}
      </div>
      {facts.subdivision_message && (
        <p className="sd-note confirm" role="status">
          {facts.subdivision_message}
        </p>
      )}
      <div className="sd-list" aria-live="polite">
        {!listed.length && (
          <button type="button" className="sd-check" onClick={list} disabled={live?.state === "loading"}>
            {live?.state === "loading" ? "Checking eservices…" : "Current list from eservices"}
          </button>
        )}
        {listed.map((code) => (
          <button
            type="button"
            key={code}
            className={sameSub(code, used) ? "on" : ""}
            aria-pressed={sameSub(code, used)}
            onClick={() => choose(code)}
          >
            {p.survey_no}/{code}
          </button>
        ))}
      </div>
      <form className="sd-enter" onSubmit={enter}>
        <label htmlFor="sdInput">Not listed? Enter it</label>
        <input
          id="sdInput"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="e.g. 2B"
          maxLength={20}
          autoComplete="off"
          aria-invalid={!!err}
          aria-describedby={err ? "sdErr" : undefined}
        />
        <button type="submit">Use</button>
      </form>
      {err && (
        <p className="sd-note confirm" id="sdErr" role="alert">
          {err}
        </p>
      )}
      {note.text && <p className={`sd-note ${note.tone}`}>{note.text}</p>}
    </div>
  );
}
