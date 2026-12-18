// The EC search itself: period/survey inputs, open tnreginet + captcha, submit the captcha, loan check of the PDF.
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api.js";
import { useStore } from "../../store/useStore.js";
import { fmtWhen } from "../../lib/format.js";
import { rememberSub, subFor } from "../shared.jsx";
import { defaultPeriod, ecFact, ecFileName, jointEcFacts, loanView, loansUrl, nilLoans, startBody } from "../ecLogic.js";
import { useCaptcha } from "./useCaptcha.js";

/** `others`: the other surveys of the block searched in the same EC (a joint EC, one captcha); [] for one survey.
 * `onStart` runs when a new search starts; `last` is the latest finished search: { sid, ec, pdf, nil }. */
export function useEcSearch({ p, st, mounted, later, target, putFacts, finishForReport, chosen, others = [], onStart }) {
  const period = useRef(defaultPeriod()).current;
  const [from, setFromRaw] = useState(period.from);
  const [to, setToRaw] = useState(period.to);
  const [sv, setSvRaw] = useState(String(p?.survey_no ?? ""));
  const [sd, setSdRaw] = useState(() => (p?.village ? subFor(p) : ""));
  const [includeParents, setIncludeParentsRaw] = useState(true);
  const [goDisabled, setGoDisabled] = useState(false);
  const [goLabel, setGoLabel] = useState("Get captcha");
  const [sdFocus, setSdFocus] = useState(0);
  const [result, setResult] = useState(null);
  const sid = useRef(null);
  const parents = useRef([]); // parent surveys the portal added to this search (148/1, 148 for 148/1A)
  const searched = useRef([]); // the other surveys of a joint EC that the portal added to this search
  const otherRows = () => others.map((q) => ({ p: q, survey: String(q.survey_no ?? ""), subdiv: subFor(q) }));
  const sharers = useRef([]); // the other surveys whose facts get this EC: [{p, ec}]
  const putShared = (patch) => sharers.current.forEach(({ p: q }) => useStore.getState().setFact(q, patch));
  const putAll = (patch) => {
    putFacts(patch);
    putShared(patch);
  };
  const last = useRef(null);
  const query = () => ({ from, to, survey: sv, subdiv: sd, includeParents, others: otherRows() });
  const sdRef = useRef(null);
  const { cap, setCap, capRef, showCaptcha } = useCaptcha();

  const resetSearch = () => {
    setGoDisabled(false);
    setGoLabel("Get captcha");
    setCap((c) => (c.visible || c.img ? { ...c, visible: false, img: "", text: "" } : c));
  };
  const setFrom = (v) => {
    resetSearch();
    setFromRaw(v);
  };
  const setTo = (v) => {
    resetSearch();
    setToRaw(v);
  };
  const setSv = (v) => {
    resetSearch();
    setIncludeParentsRaw(true);
    setSvRaw(v);
  };
  const setSd = (v) => {
    resetSearch();
    setIncludeParentsRaw(true);
    setSdRaw(v);
  };
  const setIncludeParents = (v) => {
    resetSearch();
    setIncludeParentsRaw(v);
  };
  const withoutParents = () => {
    resetSearch();
    setIncludeParentsRaw(false);
    st.ok("Parent surveys excluded for this search. Press Get captcha.");
  };

  useEffect(() => {
    if (sdFocus) sdRef.current?.focus();
  }, [sdFocus]);

  // 1. open tnreginet + get the captcha
  const startSearch = async ({ z, d, s: sr, v }) => {
    if (!z || !d || !sr || !v) return st.err("Choose zone, district, SRO and village.");
    if (!sv.trim()) return st.err("Enter the survey number.");
    setResult(null);
    last.current = null;
    onStart?.();
    setGoDisabled(true);
    st.busy("Opening tnreginet.gov.in and filling in the EC form. This can take a minute.");
    try {
      const r = await api(
        "/api/docs/ec/start-search",
        startBody({ z, d, s: sr, v, from, to, survey: sv, subdiv: sd, includeParents, others: otherRows() }),
      );
      if (!mounted.current) return;
      sid.current = r.session_id;
      parents.current = r.parent_surveys || [];
      searched.current = r.joint_surveys || [];
      setGoDisabled(true);
      showCaptcha(r.captcha_image_base64);
      if (r.ec_start_date) setFromRaw(r.ec_start_date);
      if (r.ec_end_date) setToRaw(r.ec_end_date);
      st.text("Type the characters shown in the image.");
    } catch (e) {
      if (!mounted.current) return;
      setGoDisabled(false);
      st.err(e.message);
    }
  };

  // loan check of the EC PDF
  const checkLoans = async (url) => {
    try {
      const r = await api(url);
      putFacts({ loans: r });
      putShared({ loans: r });
      const view = loanView(r);
      if (mounted.current) setResult((x) => (x?.kind === "pdf" ? { ...x, loans: { status: "done", view } } : x));
    } catch (e) {
      if (mounted.current)
        setResult((x) => (x?.kind === "pdf" ? { ...x, loans: { status: "error", message: e.message } } : x));
    }
    finishForReport();
  };

  // 2. captcha typed: search the EC
  const submitCaptcha = async () => {
    const t = cap.text.trim();
    if (!t) return st.err("Type the captcha.");
    st.busy("Searching the EC on TNREGINET. This can take a minute.");
    try {
      const r = await api("/api/docs/ec/submit-captcha", { session_id: sid.current, captcha_text: t });
      if (!mounted.current) return;
      const f = r.ec_start_date || from,
        tt = r.ec_end_date || to;
      if (r.ec_start_date) setFromRaw(r.ec_start_date);
      if (r.ec_end_date) setToRaw(r.ec_end_date);
      if (r.status === "retry") {
        showCaptcha(r.captcha_image_base64);
        setGoDisabled(true);
        if (r.ec_start_date || r.ec_end_date || /dates are now/i.test(r.message || "")) {
          return st.info(r.message);
        }
        return st.err(r.message || "Captcha incorrect. Try again.");
      }
      if (r.status === "too_many") {
        // TNREGINET: more than 200 entries -> it only emails the EC
        setGoDisabled(false);
        setGoLabel("Get captcha");
        setCap((c) => ({ ...c, visible: false }));
        const subMissing = !sd.trim();
        setResult({
          kind: "toobig",
          message: r.message,
          survey: sv,
          subdiv: sd.trim(),
          subMissing,
          parents: parents.current,
          joint: searched.current,
        });
        if (subMissing) setSdFocus((n) => n + 1);
        return st.info("TNREGINET does not show more than 200 entries on screen. See the options below.");
      }
      if (r.status !== "success") {
        setGoDisabled(false);
        setGoLabel("Get captcha");
        setCap((c) => ({ ...c, visible: false }));
        return st.err(r.message || "The EC could not be fetched. Start again.");
      }
      setGoDisabled(false);
      setGoLabel("Search again");
      if (!target && p?.id != null) rememberSub(p, sd);
      const { z: pz, d: pd, s: ps, v: pv } = chosen;
      const ec = { ...ecFact({ r, z: pz, d: pd, s: ps, v: pv, from: f, to: tt, survey: sv, subdiv: sd }), parent_surveys: parents.current };
      const J = jointEcFacts({ main: { ec }, others: target ? [] : otherRows(), searched: searched.current, sid: sid.current });
      sharers.current = J.others;
      last.current = { sid: sid.current, ec: J.main, pdf: !!(r.pdf && r.download_url), nil: !!r.nil };
      const patch = { ec: J.main };
      if (r.nil) patch.loans = nilLoans();
      putFacts(patch);
      J.others.forEach(({ p: q, ec: e }) => useStore.getState().setFact(q, r.nil ? { ec: e, loans: nilLoans() } : { ec: e }));
      setCap((c) => ({ ...c, visible: false }));
      const when = fmtWhen();
      if (r.nil) {
        later(finishForReport, 1500);
        st.ok(`EC searched on tnreginet.gov.in · ${when}`);
        setResult({ kind: "nil", message: r.message, survey: sv, village: pv?.label || "", from: f, to: tt, parents: parents.current, joint: J.main.joint });
      } else if (r.pdf && r.download_url) {
        st.ok(`EC from tnreginet.gov.in · ${when}`);
        setResult({
          kind: "pdf",
          url: r.download_url,
          fname: ecFileName(pv?.label, sv),
          loans: { status: "loading" },
          parents: parents.current,
          joint: J.main.joint,
        });
        checkLoans(loansUrl(r.download_url));
      } else {
        later(finishForReport, 2500);
        st.ok(`EC search done on tnreginet.gov.in · ${when}`);
        setResult({
          kind: "other",
          message: r.message || "",
          image: r.result_image_base64,
          text: r.result_text || "No result text",
          parents: parents.current,
          joint: J.main.joint,
        });
      }
    } catch (e) {
      if (mounted.current) {
        setGoDisabled(false);
        setGoLabel("Get captcha");
        setCap((c) => ({ ...c, visible: false }));
        st.err(e.message);
      }
    }
  };

  return {
    ...{ from, setFrom, to, setTo, sv, setSv, sd, setSd, sdRef, includeParents, setIncludeParents, withoutParents },
    ...{ goDisabled, goLabel, result, resetSearch, last, putAll, query },
    ...{ cap, setCap, capRef, startSearch, submitCaptcha },
  };
}
