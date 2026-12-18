// The village's other registration offices: after an EC, look the village up on every office's list; the user can
// then search the same survey at each office found (its own captcha), and the loans are read across all the ECs.
import { useRef, useState } from "react";
import { api } from "../../lib/api.js";
import { fmtWhen } from "../../lib/format.js";
import { joinedParts, loanView, officeChoice, officeFact, otherOfficesQuery, startBody } from "../ecLogic.js";
import { useCaptcha } from "./useCaptcha.js";

export function useEcOtherOffices({ st, mounted, chosen, search, finishForReport }) {
  const [offices, setOfficesRaw] = useState([]);
  const list = useRef([]);
  const fact = useRef(null);
  const [active, setActive] = useState(-1);
  const [joined, setJoined] = useState(null); // loanView of the loans read across the ECs
  const sid = useRef(null);
  const { cap, setCap, capRef, showCaptcha } = useCaptcha();

  const setOffices = (next) => {
    list.current = next;
    setOfficesRaw(next);
    fact.current = { ...fact.current, offices: next.map(officeFact) };
    search.putAll({ ec_offices: fact.current });
  };
  const update = (i, patch) => setOffices(list.current.map((o, j) => (j === i ? { ...o, ...patch } : o)));

  const reset = () => {
    list.current = [];
    setOfficesRaw([]);
    setActive(-1);
    setJoined(null);
    setCap((c) => ({ ...c, visible: false }));
  };

  // after an EC: the other offices that list this village (advisory: a failed lookup leaves "not looked up")
  const lookup = async () => {
    const last = search.last.current;
    const { z, d, s, v } = chosen;
    if (!last?.ec || !z || !d || !s || !v) return [];
    try {
      const r = await api(`/api/docs/ec/other-offices?${otherOfficesQuery({ z, d, s, v })}`);
      if (!mounted.current || search.last.current !== last) return [];
      fact.current = { for: last.ec.when, village: r.village || v.label };
      setOffices((r.offices || []).map((o) => ({ ...o, status: "open" })));
      return list.current;
    } catch {
      return [];
    }
  };

  const allDone = () => list.current.every((o) => o.status === "searched" || o.status === "nil");

  const start = async (i) => {
    const o = list.current[i];
    setActive(i);
    update(i, { status: "busy", message: "" });
    st.busy(`Opening tnreginet.gov.in for ${o.sro}. This can take a minute.`);
    try {
      const r = await api(
        "/api/docs/ec/start-search",
        startBody({ ...officeChoice(o), ...search.query() }),
      );
      if (!mounted.current) return;
      sid.current = r.session_id;
      update(i, { status: "captcha" });
      showCaptcha(r.captcha_image_base64);
      st.text(`Type the characters shown in the image to search ${o.sro}.`);
    } catch (e) {
      if (!mounted.current) return;
      update(i, { status: "open" });
      st.err(e.message);
    }
  };

  const submit = async () => {
    const i = active,
      o = list.current[i];
    const t = cap.text.trim();
    if (!o) return;
    if (!t) return st.err("Type the captcha.");
    st.busy(`Searching the EC at ${o.sro}. This can take a minute.`);
    try {
      const r = await api("/api/docs/ec/submit-captcha", { session_id: sid.current, captcha_text: t });
      if (!mounted.current) return;
      if (r.status === "retry") {
        showCaptcha(r.captcha_image_base64);
        return st.err(r.message || "Captcha incorrect. Try again.");
      }
      setCap((c) => ({ ...c, visible: false }));
      const q = search.query();
      const dates = { from: r.ec_start_date || q.from, to: r.ec_end_date || q.to };
      if (r.status === "too_many") {
        update(i, { status: "open", message: r.message });
        return st.info(`${o.sro} has more than 200 entries for this search. Search it on tnreginet.gov.in with a shorter period.`);
      }
      if (r.status !== "success") {
        update(i, { status: "open" });
        return st.err(r.message || "The EC could not be fetched. Try again.");
      }
      if (r.nil) {
        update(i, { status: "nil", ...dates });
        st.ok(`Nil EC at ${o.sro}: nothing registered there for this survey in the period · ${fmtWhen()}`);
      } else if (r.pdf && r.download_url) {
        update(i, { status: "searched", sid: sid.current, download_url: r.download_url, ...dates });
        st.busy("Reading the loans across the ECs…");
        const L = await api("/api/docs/ec/loans-joined", { parts: joinedParts(search.last.current, list.current) });
        if (!mounted.current) return;
        search.putAll({ loans: L });
        setJoined(loanView(L));
        st.ok(`EC from ${o.sro} read together with ${search.last.current.ec.sro} · ${fmtWhen()}`);
      } else {
        update(i, { status: "open" });
        return st.err(`TNREGINET gave no EC PDF for ${o.sro}. Search it on tnreginet.gov.in.`);
      }
      setActive(-1);
      if (allDone()) finishForReport();
    } catch (e) {
      if (!mounted.current) return;
      setCap((c) => ({ ...c, visible: false }));
      update(i, { status: "open" });
      st.err(e.message);
    }
  };

  return { offices, active, joined, cap, setCap, capRef, lookup, reset, start, submit };
}
