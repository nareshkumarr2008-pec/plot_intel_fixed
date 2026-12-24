// The home page's search: district, village (as you type, within the district) and survey number, then the buyer
// report for that survey. No login. A link whose village needs a pick arrives here filled in (store.homeSearch).
import { useEffect, useRef, useState } from "react";
import { useStore } from "../store/useStore.js";
import { useVillageSearch, useCloseOutside } from "../lib/useVillageSearch.js";
import { openReportPage } from "../lib/route.js";
import { openService } from "../lib/deepLink.js";

export default function SearchCard() {
  const districts = useStore((s) => s.meta?.districts) || [];
  const [district, setDistrict] = useState("");
  const vs = useVillageSearch({ district });
  const [survey, setSurvey] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [service, setService] = useState(null); // { dialog, name } a link asked for, opened after the pick
  const formRef = useRef(null);
  const surveyRef = useRef(null);
  useCloseOutside(formRef, !!vs.list, vs.close);

  const homeSearch = useStore((s) => s.homeSearch);
  const { prefill } = vs;
  useEffect(() => {
    if (!homeSearch) return;
    useStore.getState().setHomeSearch(null);
    setDistrict(homeSearch.district || "");
    setSurvey(homeSearch.survey || "");
    prefill(homeSearch.text, homeSearch.matches);
    setService(homeSearch.service || null);
    const then = homeSearch.service ? `, then ${homeSearch.service.name} opens for it` : "";
    setNote(homeSearch.matches.length > 1 ? `More than one village has this name. Choose yours from the list${then}.` : "");
  }, [homeSearch, prefill]);

  const submit = (e) => {
    e.preventDefault();
    const picked = vs.chosen || (vs.list?.length === 1 ? vs.list[0] : null);
    if (!picked) return setError("Choose your village from the list.");
    if (!vs.chosen) vs.choose(picked);
    if (!survey.trim()) {
      surveyRef.current?.focus();
      return setError("Type the survey number, for example 148 or 148/2.");
    }
    setError("");
    if (picked.n === 0 || picked.source) {
      const [rawSv, rawSub = ""] = survey.trim().split("/");
      useStore.getState().selectParcel(
        {
          id: `place-${picked.code}-${survey.trim() || "loc"}`,
          district: picked.district || "",
          taluk: picked.taluk || "",
          village: picked.name,
          survey_no: rawSv.trim() || "-",
          subdiv: rawSub.trim(),
          centroid: [+picked.lat, +picked.lng],
          rev_codes: {},
          directoryOnly: true,
        },
        +picked.lng,
        +picked.lat,
      );
      setNote(`${picked.name} is loaded for record lookups below (rural cadastral map polygons are not available here).`);
      document.getElementById("homeActiveToolTitle")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (service) return openService(String(picked.code), survey.trim(), service.dialog);
    openReportPage(picked.code, survey.trim());
  };

  return (
    <form ref={formRef} className="search-card" autoComplete="off" onSubmit={submit} onKeyDown={(e) => e.key === "Escape" && vs.close()}>
      <label className="sc-field">
        <span>District</span>
        <select
          value={district}
          onChange={(e) => {
            setDistrict(e.target.value);
            vs.reset();
          }}
        >
          <option value="">All districts</option>
          {districts.map((d) => (
            <option key={d.code ?? d.name} value={d.name}>
              {d.name}
            </option>
          ))}
        </select>
      </label>
      <div className="sc-field sc-village">
        <label htmlFor="scVillage">Village</label>
        <input
          id="scVillage"
          placeholder="Start typing the village name"
          value={vs.text}
          onChange={(e) => {
            setError("");
            setNote("");
            vs.search(e.target.value);
          }}
          aria-autocomplete="list"
          aria-expanded={!!vs.list}
        />
        {vs.chosen && (
          <small className="sc-picked">
            {vs.chosen.taluk}
            {vs.chosen.district ? `, ${vs.chosen.district}` : ""}
          </small>
        )}
        {note && (
          <p className="sc-note" role="status">
            {note}
          </p>
        )}
        {vs.list && (
          <div className="sc-list" role="listbox" aria-label="Villages">
            {vs.list.length ? (
              vs.list.map((v) => (
                <button
                  type="button"
                  role="option"
                  aria-selected="false"
                  key={`${v.code}-${v.district || ""}-${v.taluk || ""}`}
                  onClick={() => {
                    vs.choose(v);
                    setError("");
                    setNote("");
                    surveyRef.current?.focus();
                  }}
                >
                  {v.name}
                  <small>
                    {v.taluk}
                    {v.district ? `, ${v.district}` : ""}
                    {v.n === 0 ? " · Urban / directory" : ""}
                  </small>
                </button>
              ))
            ) : (
              <p className="sc-none">No village found{district ? ` in ${district}` : ""}.</p>
            )}
          </div>
        )}
      </div>
      <label className="sc-field">
        <span>Survey number</span>
        <input
          ref={surveyRef}
          inputMode="text"
          placeholder="For example 148/2"
          value={survey}
          onChange={(e) => {
            setError("");
            setSurvey(e.target.value);
          }}
        />
      </label>
      {error && (
        <p className="sc-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="sc-go">
        {service ? `Open ${service.name}` : "Check this plot"}
      </button>
    </form>
  );
}
