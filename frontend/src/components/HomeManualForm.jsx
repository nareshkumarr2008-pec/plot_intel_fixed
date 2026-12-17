// Manual District / Taluk / Village / Survey selector for Home tools when no map parcel is loaded yet.
import { useEffect, useState } from "react";
import { api, enc } from "../lib/api.js";
import { toList } from "../lib/names.js";
import { useStore } from "../store/useStore.js";
import { hierarchy, picked, ListSelect } from "../docs/shared.jsx";

export default function HomeManualForm({ tool }) {
  const [H, setH] = useState([]);
  const [dIdx, setDIdx] = useState("");
  const [tIdx, setTIdx] = useState("");
  const [villages, setVillages] = useState([]);
  const [vIdx, setVIdx] = useState("");
  const [survey, setSurvey] = useState("");
  const [sub, setSub] = useState("");
  const [err, setErr] = useState("");
  const [loadingV, setLoadingV] = useState(false);

  useEffect(() => {
    let alive = true;
    hierarchy("patta")
      .then((list) => alive && setH(list))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  const dObj = picked(H, dIdx);
  const taluks = dObj?.children || [];
  const tObj = picked(taluks, tIdx);
  const vObj = picked(villages, vIdx);

  const onDistrict = (val) => {
    setDIdx(val);
    setTIdx("");
    setVIdx("");
    setVillages([]);
    setErr("");
  };

  const onTaluk = async (val) => {
    setTIdx(val);
    setVIdx("");
    setVillages([]);
    setErr("");
    const dt = picked(H, dIdx);
    const tl = picked(taluks, val);
    if (!dt || !tl) return;
    setLoadingV(true);
    try {
      const res = await api(`/api/docs/patta/villages?district=${enc(dt.label)}&taluk=${enc(tl.label)}`);
      setVillages(toList(res));
    } catch {
      setVillages([]);
    } finally {
      setLoadingV(false);
    }
  };

  const onApply = (e) => {
    e.preventDefault();
    setErr("");
    if (!dObj || !tObj || !vObj) return setErr("Choose District, Taluk and Village (or load a plot above).");
    if (!survey.trim()) return setErr("Enter a survey number.");
    const manualParcel = {
      id: `manual-${dObj.value}-${tObj.value}-${vObj.value}-${survey.trim()}`,
      district: dObj.label,
      taluk: tObj.label,
      village: vObj.label,
      survey_no: survey.trim(),
      subdiv: sub.trim(),
      rev_codes: { district: dObj.value, taluk: tObj.value, village: vObj.value },
    };
    useStore.getState().selectParcel(manualParcel, null, null);
  };

  return (
    <form className="home-manual-form" onSubmit={onApply}>
      <div className="dgrid4">
        <label>
          District
          <ListSelect aria-label="Manual District" list={H} value={dIdx} onChange={onDistrict} />
        </label>
        <label>
          Taluk
          <ListSelect aria-label="Manual Taluk" list={taluks} value={tIdx} onChange={onTaluk} />
        </label>
        <label>
          Village
          <ListSelect
            aria-label="Manual Village"
            list={villages}
            value={vIdx}
            onChange={(v) => {
              setVIdx(v);
              setErr("");
            }}
          />
        </label>
        <label>
          Survey number
          <input
            aria-label="Manual Survey number"
            placeholder="e.g. 609"
            value={survey}
            onChange={(e) => setSurvey(e.target.value)}
          />
        </label>
      </div>
      <div className="drow" style={{ marginTop: 10 }}>
        <label style={{ maxWidth: 160 }}>
          Sub-division
          <input
            aria-label="Manual Sub-division"
            placeholder="If any"
            value={sub}
            onChange={(e) => setSub(e.target.value)}
          />
        </label>
        <button type="submit" className="dbtn" style={{ marginTop: 0, minHeight: 44, padding: "10px 20px" }} disabled={loadingV}>
          {loadingV ? "Loading villages…" : `Continue to ${tool.label}`}
        </button>
      </div>
      {err && <div className="derr" style={{ marginTop: 8 }}>{err}</div>}
    </form>
  );
}
