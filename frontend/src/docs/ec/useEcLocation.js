// Zone / district / SRO / village lists of the EC form, the "which office is this village in" lookup and the
// handlers that keep the dependent selects in step.
import { useState } from "react";
import { api, enc } from "../../lib/api.js";
import { toList } from "../../lib/names.js";
import { checkFetcher, hierarchy, picked } from "../shared.jsx";
import { ecPick, guessHierarchy, rankMatches, resolveCodes } from "../ecLogic.js";

const idx = (list, o) => (o && list.includes(o) ? String(list.indexOf(o)) : "");

export function useEcLocation({ p, st, mounted, onManualPick }) {
  const [H, setH] = useState([]);
  const [sel, setSel] = useState({ z: "", d: "", s: "", v: "" });
  const [auto, setAuto] = useState({ z: false, d: false, s: false, v: false });
  const [villages, setVillages] = useState([]);
  const [hint, setHint] = useState({ kind: "default" });
  const [alts, setAlts] = useState([]);

  const dists = picked(H, sel.z)?.children || [];
  const sros = picked(dists, sel.d)?.children || [];
  const pz = picked(H, sel.z),
    pd = picked(dists, sel.d),
    ps = picked(sros, sel.s),
    pv = picked(villages, sel.v);

  // load hierarchy list once without locking the UI (used on open so manual dropdowns are ready right away)
  const initHierarchy = async () => {
    try {
      const [, Hl] = await Promise.all([checkFetcher(), hierarchy("ec")]);
      if (mounted.current) setH(Hl);
      return Hl;
    } catch (e) {
      if (mounted.current) st.err(e.message);
      return null;
    }
  };

  // village list of the chosen SRO
  const loadVillages = async (z, d, sr, wantCode, wantName) => {
    setVillages([]);
    setSel((x) => ({ ...x, v: "" }));
    setAuto((a) => ({ ...a, v: false }));
    if (!z || !d || !sr) return null;
    st.busy("Loading villages for this SRO…");
    try {
      const list = toList(
        await api(`/api/docs/ec/villages?zone=${enc(z.value)}&district=${enc(d.value)}&sro=${enc(sr.value)}`),
      );
      if (!mounted.current) return null;
      const hit = ecPick(list, wantCode, wantName ?? p?.village ?? "");
      setVillages(list);
      setSel((x) => ({ ...x, v: idx(list, hit) }));
      setAuto((a) => ({ ...a, v: !!hit }));
      st.clear();
      return hit;
    } catch (e) {
      if (mounted.current) st.err(e.message);
      return null;
    }
  };

  // select zone/district/SRO/village by fetcher codes (used by the village->SRO lookup)
  const selectCodes = async (m, Hl) => {
    const { z, d, s: sr } = resolveCodes(Hl, m);
    const D = z?.children || [],
      S = d?.children || [];
    setSel((x) => ({ ...x, z: idx(Hl, z), d: idx(D, d), s: idx(S, sr) }));
    setAuto((a) => ({ ...a, z: !!z, d: !!d, s: !!sr }));
    const v = await loadVillages(z, d, sr, m.village_code, m.village);
    return { z, d, s: sr, v };
  };

  // on auto-detect: find the registration office and fill the lists in parallel. Resolves {found, picks, altsCount}.
  const locate = async () => {
    let found = null,
      picks = null,
      altsCount = 0;
    try {
      st.busy("Finding the registration office for this village…");
      const [, Hl, findRes] = await Promise.all([
        checkFetcher(),
        hierarchy("ec"),
        api(`/api/docs/ec/find-village?name=${enc(p?.village || "")}&district_hint=${enc(p?.district || "")}`).catch(() => null),
      ]);
      if (!mounted.current) return { found, picks, altsCount };
      setH(Hl);
      if (findRes) {
        const rk = rankMatches(findRes.matches);
        found = rk.found;
        altsCount = rk.alts.length;
        setAlts(rk.alts);
      }
      st.clear();
      if (found) {
        setHint({ kind: "found", found });
        picks = await selectCodes(found, Hl);
      } else {
        const g = guessHierarchy(Hl, p);
        const D = g.zone?.children || [],
          S = g.dist?.children || [];
        setSel((x) => ({ ...x, z: idx(Hl, g.zone), d: idx(D, g.dist), s: idx(S, g.sro) }));
        setAuto((a) => ({ ...a, z: !!g.zone, d: !!g.dist, s: !!g.sro }));
        const v = await loadVillages(g.zone, g.dist, g.sro, null, p?.village || "");
        picks = g.zone && g.dist && g.sro && v ? { z: g.zone, d: g.dist, s: g.sro, v } : null;
        setHint({
          kind: "nomatch",
          hasAlts: altsCount > 0,
          auto: { z: !!g.zone, d: !!g.dist, s: !!g.sro, v: !!v },
          sro: g.sro?.label || "",
          dist: g.dist?.label || "",
          village: v?.label || "",
        });
      }
    } catch (e) {
      if (mounted.current) st.err(e.message);
    }
    return { found, picks, altsCount };
  };

  const resetToManual = () => {
    setAuto({ z: false, d: false, s: false, v: false });
    setAlts([]);
    setHint({ kind: "manual" });
    st.clear();
  };

  const onZone = (v) => {
    onManualPick?.();
    setSel({ z: v, d: "", s: "", v: "" });
    setAuto({ z: false, d: false, s: false, v: false });
    setVillages([]);
  };
  const onDistrict = (v) => {
    onManualPick?.();
    setSel((x) => ({ ...x, d: v, s: "", v: "" }));
    setAuto((a) => ({ ...a, d: false, s: false, v: false }));
    setVillages([]);
  };
  const onSro = (v) => {
    onManualPick?.();
    setSel((x) => ({ ...x, s: v }));
    setAuto((a) => ({ ...a, s: false, v: false }));
    loadVillages(pz, pd, picked(sros, v), null, p?.village || "");
  };
  const onVillage = (v) => {
    onManualPick?.();
    setSel((x) => ({ ...x, v }));
    setAuto((a) => ({ ...a, v: false }));
  };

  return {
    H,
    sel,
    auto,
    villages,
    hint,
    alts,
    dists,
    sros,
    chosen: { z: pz, d: pd, s: ps, v: pv },
    initHierarchy,
    locate,
    resetToManual,
    selectCodes,
    onZone,
    onDistrict,
    onSro,
    onVillage,
  };
}
