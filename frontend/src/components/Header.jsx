// Masthead: logo, demo tag, "Go to district", village and survey search, Upload EC / Patta.
import { useEffect, useRef, useState } from "react";
import { useStore } from "../store/useStore.js";
import { useVillageSearch, useCloseOutside } from "../lib/useVillageSearch.js";
import ProductSwitch from "./ProductSwitch.jsx";
import { goTo } from "../map/navigation.js";
import SurveyNotice from "./SurveyNotice.jsx";
import { splitSurvey } from "./surveyNotice.js";
import { chooseAllSubdivisions, rememberSub } from "../lib/subdiv.js";
import { openHomePage } from "../lib/route.js";
import TngisAccountButtons from "./TngisAccountButtons.jsx";

const goHome = (e) => {
  e.preventDefault();
  openHomePage();
};

const VILLAGE_ZOOM = 15.5;

function DistrictSelect({ onDistrictChange }) {
  const districts = useStore((s) => s.meta?.districts);
  const ds = districts || [];
  const [selected, setSelected] = useState("");
  return (
    <select
      id="dSel"
      aria-label="Go to district"
      value={selected}
      onChange={(e) => {
        const val = e.target.value;
        setSelected(val);
        const d = ds[val];
        onDistrictChange?.(d ? d.name : "");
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
        <option key={d.code ?? i} value={String(i)}>
          {d.name}
        </option>
      ))}
    </select>
  );
}

function VillageList({ list, onChoose }) {
  if (!list) return null;
  return (
    <div id="vList">
      {list.length ? (
        list.map((v) => (
          <button type="button" key={`${v.code}-${v.district || ""}-${v.taluk || ""}`} onClick={() => onChoose(v)}>
            {v.name}{" "}
            <small>
              · {v.taluk}
              {v.district ? ", " + v.district : ""} · {v.n === 0 ? "Urban / directory" : `LGD ${v.code}`}
            </small>
          </button>
        ))
      ) : (
        <div className="none">
          <small>No village found</small>
        </div>
      )}
    </div>
  );
}

function VillageSearch({ district = "" }) {
  const vs = useVillageSearch({ district });
  const { text, list, close, reset } = vs;
  const sel = vs.chosen?.code ?? null;
  const [survey, setSurvey] = useState("");
  const [parentHit, setParentHit] = useState(null); // ParcelInfo found by its parent survey
  const shownId = useStore((s) => s.parcel?.id);
  const surveyRef = useRef(null);
  const formRef = useRef(null);
  useCloseOutside(formRef, !!list, close);
  useEffect(() => {
    if (shownId) close();
  }, [shownId, close]);
  useEffect(() => {
    reset();
  }, [district, reset]);

  const onInput = (e) => vs.search(e.target.value);
  const choose = (v) => {
    vs.choose(v);
    useStore.getState().mapApi?.flyTo({ center: [+v.lng, +v.lat], zoom: VILLAGE_ZOOM });
    surveyRef.current?.focus();
  };
  const submit = async (ev) => {
    ev.preventDefault();
    const picked = vs.chosen || (list?.length === 1 ? list[0] : null);
    const code = sel || picked?.code;
    if (!code) return useStore.getState().setHint("Choose a village from the list first.");
    if (!sel && picked) choose(picked);
    if (picked?.n === 0) {
      useStore.getState().mapApi?.flyTo({ center: [+picked.lng, +picked.lat], zoom: VILLAGE_ZOOM });
      useStore.getState().setHint(
        `No survey polygons are mapped for ${picked.name} — zoomed to location. Use Home tools (EC / TSLR / Patta) for records.`,
      );
      return;
    }
    if (!survey.trim()) {
      surveyRef.current?.focus();
      return;
    }
    setParentHit(null);
    const p = await goTo(code, survey.trim());
    if (!p) return;
    const requestedSub = splitSurvey(survey.trim()).sub;
    if (requestedSub) rememberSub(p, requestedSub);
    else chooseAllSubdivisions(p);
    if (p.match !== "parent") return;
    setParentHit(p);
  };

  return (
    <form
      ref={formRef}
      className="search"
      id="searchForm"
      autoComplete="off"
      onSubmit={submit}
      onKeyDown={(e) => e.key === "Escape" && close()}
    >
      <input
        id="qVillage"
        placeholder="Village"
        aria-label="Village"
        value={text}
        onChange={onInput}
      />
      <VillageList list={list} onChoose={choose} />
      <input
        id="qSurvey"
        ref={surveyRef}
        placeholder="Survey number"
        aria-label="Survey number"
        value={survey}
        onChange={(e) => setSurvey(e.target.value)}
      />
      <button type="submit">Find</button>
      {parentHit && parentHit.id === shownId && (
        <SurveyNotice parcel={parentHit} onClose={() => setParentHit(null)} />
      )}
    </form>
  );
}

function DemoTag() {
  const districts = useStore((s) => s.meta?.districts);
  const ds = districts || [];
  const where = ds.length > 3 ? `${ds.length} districts` : ds.map((d) => d.name).join(", ");
  return (
    <span className="tag" id="dTag">
      {where ? `Demo · ${where}` : "Demo"}
    </span>
  );
}

/** Keep --header-h equal to the header's height: on phones the header wraps to several rows and the map starts
 * below it (a fixed top let the map cover the header's last buttons). */
function useHeaderHeight(ref) {
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const set = () => document.documentElement.style.setProperty("--header-h", `${Math.ceil(el.getBoundingClientRect().height)}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
}

export default function Header() {
  const ref = useRef(null);
  const [district, setDistrict] = useState("");
  useHeaderHeight(ref);
  return (
    <header ref={ref}>
      <h1>
        <a href="#" className="hd-home" id="hdHome" title="Home page" onClick={goHome}>
          Plot<span>Choice</span>
        </a>
      </h1>
      <DemoTag />
      <ProductSwitch />
      <DistrictSelect onDistrictChange={setDistrict} />
      <VillageSearch district={district} />
      <button
        type="button"
        className="hd-up hd-tools"
        id="hdTools"
        title="Calculators, unit converters, SRO and owner lookup, glossary"
        onClick={() => useStore.getState().openDialog("tools", {})}
      >
        <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 7h16M4 12h16M4 17h10" />
        </svg>
        Tools
      </button>
      <button
        type="button"
        className="hd-up"
        id="hdUpload"
        title="Upload an EC or Patta to find the plot and prepare the report"
        onClick={() => useStore.getState().openDialog("upload", { fromHeader: true })}
      >
        <svg className="ico" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 16V4M6 9l6-6 6 6M5 20h14" />
        </svg>
        Upload EC / Patta
      </button>
      <TngisAccountButtons
        loginId="hdLogin"
        logoutId="hdLogout"
        loginClassName="hd-up"
        logoutClassName="hd-up"
        loginText="Login"
      />
    </header>
  );
}
