// Find your SRO, find the property owner (Patta), and the glossary.
import { useEffect, useRef, useState } from "react";
import { DS } from "../../lib/dataSource.js";
import { useStore } from "../../store/useStore.js";
import { goTo } from "../../map/navigation.js";
import { GLOSSARY, GROUPS, searchGlossary } from "../glossary.js";
import { sroRows } from "../sro.js";

// ---------------------------------------------------------------- find your SRO

export function FindSro() {
  const parcel = useStore((s) => s.parcel);
  const [village, setVillage] = useState(parcel?.village || "");
  const [district, setDistrict] = useState(parcel?.district || "");
  const [res, setRes] = useState(null); // {rows, indexed} | {error}
  const [busy, setBusy] = useState(false);

  const search = async (e) => {
    e?.preventDefault();
    if (village.trim().length < 3) return setRes({ error: "Type at least 3 letters of the village name." });
    setBusy(true);
    try {
      const r = await DS.findSro(village.trim(), district.trim());
      setRes({ rows: sroRows(r), indexed: r.indexed_villages });
    } catch (err) {
      setRes({ error: err.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={search}>
      <div className="dhint">
        The Sub-Registrar's Office (SRO) where documents for a village are registered and its EC is issued. The
        registration district can differ from the revenue district.
      </div>
      <div className="tl-row">
        <label htmlFor="sroVillage">
          Village
          <input id="sroVillage" value={village} onChange={(e) => setVillage(e.target.value)} autoFocus />
        </label>
        <label htmlFor="sroDistrict">
          District (helps when names repeat)
          <input id="sroDistrict" value={district} onChange={(e) => setDistrict(e.target.value)} />
        </label>
      </div>
      <button type="submit" className="dbtn" id="sroGo" disabled={busy}>
        {busy ? "Searching…" : "Find SRO"}
      </button>
      {res?.error && <div className="derr">{res.error}</div>}
      {res?.rows &&
        (res.rows.length ? (
          <table className="dtab tl-res" id="sroRes">
            <tbody>
              <tr>
                <th>Village</th>
                <th>SRO</th>
                <th>Registration district</th>
                <th>Zone</th>
              </tr>
              {res.rows.map((r) => (
                <tr key={r.key} className={r.best ? "tl-best" : ""}>
                  <td>{r.village}</td>
                  <td>
                    <b>{r.sro}</b>
                  </td>
                  <td>{r.district}</td>
                  <td>{r.zone}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div className="dhint" id="sroNone">
            No village with that name in the {res.indexed ? res.indexed.toLocaleString("en-IN") + " " : ""}villages
            loaded from TNREGINET so far. Check the spelling, or search the EC form on tnreginet.gov.in.
          </div>
        ))}
      {res?.rows?.length > 1 && (
        <div className="dhint">Several villages share this name; the highlighted row is the closest match for the district.</div>
      )}
    </form>
  );
}

// ---------------------------------------------------------------- find the property owner

export function FindOwner() {
  const parcel = useStore((s) => s.parcel);
  const [text, setText] = useState("");
  const [list, setList] = useState(null);
  const [sel, setSel] = useState(null);
  const [survey, setSurvey] = useState("");
  const [msg, setMsg] = useState("");
  const seq = useRef(0);
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);

  const openPatta = () => useStore.getState().openDialog("eservices", { kind: "patta" });

  const onVillage = (v) => {
    setText(v);
    setSel(null);
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const id = ++seq.current;
      if (v.trim().length < 2) return setList(null);
      try {
        const r = await DS.searchVillages(v.trim());
        if (id === seq.current) setList(r);
      } catch {
        if (id === seq.current) setList(null);
      }
    }, 200);
  };

  const find = async (e) => {
    e.preventDefault();
    if (!sel) return setMsg("Choose the village from the list.");
    if (!survey.trim()) return setMsg("Enter the survey number.");
    setMsg("Finding the plot…");
    const p = await goTo(sel.code, survey.trim());
    if (!p) return setMsg(`Survey ${survey.trim()} was not found in ${sel.name}.`);
    openPatta();
  };

  return (
    <>
      <div className="dhint">
        The owner's name is read from the Patta on eservices.tn.gov.in (the Revenue Department), with an OTP sent to
        your mobile. Owner details are shown for this request only.
      </div>
      {parcel && (
        <div className="tl-plot" id="ownSelected">
          Selected plot: survey <b>{parcel.survey_no}</b>, {parcel.village}
          <button type="button" className="dbtn" id="ownUseSelected" onClick={openPatta}>
            Find the owner of this plot
          </button>
        </div>
      )}
      <form onSubmit={find} autoComplete="off">
        <div className="tl-row">
          <label htmlFor="ownVillage">
            {parcel ? "Or another village" : "Village"}
            <input id="ownVillage" value={text} onChange={(e) => onVillage(e.target.value)} />
          </label>
          <label htmlFor="ownSurvey">
            Survey number
            <input id="ownSurvey" value={survey} onChange={(e) => setSurvey(e.target.value)} />
          </label>
        </div>
        {list && !sel && (
          <div className="tl-list" id="ownList">
            {list.length ? (
              list.slice(0, 8).map((v) => (
                <button
                  type="button"
                  key={v.code}
                  onClick={() => {
                    setSel(v);
                    setText(v.name);
                    setList(null);
                  }}
                >
                  {v.name} <small>· {v.taluk}{v.district ? ", " + v.district : ""}</small>
                </button>
              ))
            ) : (
              <small>No village found</small>
            )}
          </div>
        )}
        <button type="submit" className="dbtn" id="ownGo">
          Find the owner
        </button>
      </form>
      {msg && <div className="dhint" id="ownMsg">{msg}</div>}
    </>
  );
}

// ---------------------------------------------------------------- glossary

export function Glossary() {
  const [q, setQ] = useState("");
  const hits = searchGlossary(q);
  const groups = q ? [null] : GROUPS;
  return (
    <>
      <label htmlFor="glQ">
        Search {GLOSSARY.length} words (English or Tamil)
        <input id="glQ" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. patta, poramboke, பட்டா" autoFocus />
      </label>
      <div className="tl-gloss" id="glList">
        {groups.map((g) => {
          const rows = g ? hits.filter((h) => h.group === g) : hits;
          if (!rows.length) return null;
          return (
            <section key={g || "hits"}>
              {g && <h4>{g}</h4>}
              <dl>
                {rows.map((h) => (
                  <div key={h.term} data-term={h.term}>
                    <dt>
                      {h.term} {h.tamil && <span lang="ta">{h.tamil}</span>}
                    </dt>
                    <dd>
                      {h.meaning}
                      {h.see.length > 0 && <small> See also: {h.see.join(", ")}.</small>}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          );
        })}
        {!hits.length && <div className="dhint">No word matches “{q}”.</div>}
      </div>
    </>
  );
}
