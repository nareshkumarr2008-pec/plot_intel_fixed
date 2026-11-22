// Masthead: logo, DEMO tag, "Go to district", village + survey search, Upload EC / Patta.
import { useEffect, useRef, useState } from "react";
import { DS } from "../lib/dataSource.js";
import { useStore } from "../store/useStore.js";
import { goTo } from "../map/navigation.js";

function DistrictSelect() {
  const meta = useStore((s) => s.meta);
  const ds = meta?.districts || [];
  return (
    <select
      id="dSel"
      title="Go to district"
      aria-label="Go to district"
      value=""
      onChange={(e) => {
        const d = ds[e.target.value];
        if (d)
          useStore.getState().mapApi?.fitBounds(
            [
              [d.bbox[0], d.bbox[1]],
              [d.bbox[2], d.bbox[3]],
            ],
            { padding: 30 },
          );
      }}
    >
      <option value="">Go to district…</option>
      {ds.map((d, i) => (
        <option key={d.code ?? i} value={i}>
          {d.name}
        </option>
      ))}
    </select>
  );
}

function VillageSearch() {
  const [text, setText] = useState("");
  const [survey, setSurvey] = useState("");
  const [list, setList] = useState(null); // null = closed
  const [sel, setSel] = useState(null); // chosen village code
  const timer = useRef(null);
  const surveyRef = useRef(null);
  const seq = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);

  const onInput = (e) => {
    const v = e.target.value;
    setText(v);
    setSel(null);
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const q = v.trim();
      if (q.length < 2) return setList(null);
      const id = ++seq.current;
      try {
        const res = await DS.searchVillages(q);
        if (id === seq.current) setList(res);
      } catch (err) {
        if (id === seq.current) setList(null);
      }
    }, 200);
  };
  const choose = (v) => {
    setSel(v.code);
    setText(v.name);
    setList(null);
    useStore.getState().mapApi?.flyTo({ center: [+v.lng, +v.lat], zoom: 15.5 });
    surveyRef.current?.focus();
  };
  const submit = (ev) => {
    ev.preventDefault();
    if (!sel) return useStore.getState().setHint("Pick a village from the list first");
    if (survey.trim()) goTo(sel, survey.trim());
  };

  return (
    <form className="search" id="searchForm" autoComplete="off" onSubmit={submit}>
      <input
        id="qVillage"
        placeholder="Village (type to search)"
        aria-label="Village"
        style={{ width: 250 }}
        value={text}
        onChange={onInput}
      />
      <div id="vList" style={{ display: list ? "block" : "none" }}>
        {list &&
          (list.length ? (
            list.map((v) => (
              <div key={v.code} onClick={() => choose(v)}>
                {v.name}{" "}
                <small>
                  · {v.taluk}
                  {v.district ? ", " + v.district : ""} · LGD {v.code}
                </small>
              </div>
            ))
          ) : (
            <div>
              <small>No village found</small>
            </div>
          ))}
      </div>
      <input
        id="qSurvey"
        ref={surveyRef}
        placeholder="Survey no."
        aria-label="Survey number"
        style={{ width: 120 }}
        value={survey}
        onChange={(e) => setSurvey(e.target.value)}
      />
      <button type="submit">Find</button>
    </form>
  );
}

export default function Header() {
  const meta = useStore((s) => s.meta);
  const ds = meta?.districts || [];
  return (
    <header>
      <h1>
        Plot<span>Choice</span>
      </h1>
      <span className="tag" id="dTag">
        {meta ? "DEMO · " + (ds.length > 3 ? `${ds.length} districts` : ds.map((d) => d.name).join(", ")) : "DEMO"}
      </span>
      <DistrictSelect />
      <VillageSearch />
      <button
        type="button"
        className="hd-up"
        id="hdUpload"
        title="Upload an EC or Patta: PlotChoice finds the plot and prepares the report"
        onClick={() => useStore.getState().openDialog("upload", { fromHeader: true })}
      >
        <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 16V4M6 9l6-6 6 6M5 20h14" />
        </svg>
        Upload EC / Patta
      </button>
    </header>
  );
}
