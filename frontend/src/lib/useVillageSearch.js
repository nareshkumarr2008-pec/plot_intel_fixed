// Village search as you type: the header's search on the map and the home page's search card both use it.
// list is null while closed, [] when nothing matched. With `district` set, only that district's villages are listed.
import { useCallback, useEffect, useRef, useState } from "react";
import { DS } from "./dataSource.js";

export const SEARCH_DELAY_MS = 200;
export const MIN_QUERY = 2;

/** close the village list on a click outside the form */
export function useCloseOutside(formRef, open, close) {
  useEffect(() => {
    if (!open) return undefined;
    const onOutside = (e) => {
      if (!formRef.current?.contains(e.target)) close();
    };
    document.addEventListener("pointerdown", onOutside, true);
    document.addEventListener("mousedown", onOutside, true);
    return () => {
      document.removeEventListener("pointerdown", onOutside, true);
      document.removeEventListener("mousedown", onOutside, true);
    };
  }, [formRef, open, close]);
}

const sameName = (a, b) => String(a || "").trim().toLowerCase() === String(b || "").trim().toLowerCase();

export function useVillageSearch({ district = "" } = {}) {
  const [text, setText] = useState("");
  const [list, setList] = useState(null);
  const [chosen, setChosen] = useState(null);
  const timer = useRef(null);
  const seq = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);

  const search = (value) => {
    setText(value);
    setChosen(null);
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const q = value.trim();
      const id = ++seq.current;
      if (q.length < MIN_QUERY) return setList(null);
      try {
        const res = await DS.searchVillages(q, district);
        if (id !== seq.current) return;
        setList(district ? res.filter((v) => !v.district || sameName(v.district, district)) : res);
      } catch {
        if (id === seq.current) setList(null);
      }
    }, SEARCH_DELAY_MS);
  };

  const choose = (v) => {
    setChosen(v);
    setText(v.name);
    setList(null);
  };

  const reset = useCallback(() => {
    clearTimeout(timer.current);
    seq.current++;
    setText("");
    setChosen(null);
    setList(null);
  }, []);

  /** show `value` in the box with `found` already listed (a link's village that needs a pick) */
  const prefill = useCallback((value, found) => {
    clearTimeout(timer.current);
    seq.current++;
    setText(value);
    setChosen(null);
    setList(found);
  }, []);

  const close = useCallback(() => setList(null), []);
  return { text, list, chosen, search, choose, close, reset, prefill };
}
