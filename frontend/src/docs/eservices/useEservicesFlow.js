// State machine of the Patta / FMB / A-Register dialog: fill the form in the background, ask for the OTP,
// submit it, save the record to the plot's facts and (land report) go on to the next step.
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api.js";
import { useStore } from "../../store/useStore.js";
import { checkFetcher, rememberSub } from "../shared.jsx";
import { advance } from "../chain.js";
import {
  eservicesBody,
  parseSubdivs,
  isMobile,
  isOtp,
  maskMobile,
  aregFact,
  fmbFact,
  pattaFact,
} from "../eservices.logic.js";
import { saveMobile } from "./saveMobile.js";
import { useEserviceStatus } from "./useEserviceStatus.js";
import { useEserviceInputs } from "./useEserviceInputs.js";

export function useEservicesFlow({ p, kind, forReport }) {
  const isFmb = kind === "fmb",
    isAreg = kind === "areg",
    surveyOnly = isFmb || isAreg;

  const { st, rich, S, alive } = useEserviceStatus();
  const { vals, vref, setV, changeProps } = useEserviceInputs(p, () => startFill());
  const [otpShown, setOtpShown] = useState(false);
  const [goLabel, setGoLabel] = useState("Get OTP");
  const [result, setResult] = useState(null); // {r, sid}

  const started = useRef(false);
  const sid = useRef(null);
  const filled = useRef(null); // promise of the background form fill
  const timer = useRef(null);
  const otpInput = useRef(null);
  const [otpFocus, setOtpFocus] = useState(0);

  useEffect(() => () => clearTimeout(timer.current), []); // closing the dialog stops the "next step" timer
  useEffect(() => {
    if (otpFocus) otpInput.current?.focus();
  }, [otpFocus]);

  const body = (mob = "") => eservicesBody(kind, p, surveyOnly ? { ...vref.current, by: "survey" } : vref.current, mob);
  const by = () => (surveyOnly ? "survey" : vref.current.by);

  const otpAsked = (mob, r = {}) => {
    S.clear();
    setOtpShown(true);
    setGoLabel("Resend OTP");
    setOtpFocus((n) => n + 1);
    S.rich({ kind: "otp", who: maskMobile(mob), r });
  };

  // "Survey 374 has sub-divisions on eservices: 1, 2, 3. Enter one…" -> one button per sub-division
  const offerSubdivs = (msg) => {
    const list = parseSubdivs(msg);
    if (!list.length) return;
    S.rich({ kind: "subdivs", survey: vref.current.survey, list });
  };
  const onPickSub = (v) => {
    setV("sub", v);
    startFill();
  };

  // Start filling eservices straight away (district, taluk, village, survey). Only Get OTP needs the mobile.
  const startFill = () => {
    if (!p.district || !p.taluk || !p.village) {
      S.err("This plot has no district/taluk/village on the map.");
      return null;
    }
    if (by() === "survey" && !vref.current.survey.trim()) return null;
    sid.current = null;
    S.busy("Opening eservices.tn.gov.in and choosing district / taluk / village… type your mobile number meanwhile");
    const pr = api(`/api/docs/${kind}/start-search`, body())
      .then((r) => {
        sid.current = r.session_id;
        S.ok("eservices form filled. Enter your mobile number and press Get OTP.");
        return true;
      })
      .catch((e) => {
        S.err(e.message);
        filled.current = null;
        offerSubdivs(e.message);
        return false;
      });
    filled.current = pr;
    return pr;
  };

  const onGo = async () => {
    const mob = vref.current.mobile.trim();
    if (!isMobile(mob)) return S.err("Enter a 10-digit mobile number.");
    saveMobile(mob);
    if (by() === "survey" && !vref.current.survey.trim()) return S.err("Enter the survey number.");
    if (by() === "patta" && !vref.current.patta.trim()) return S.err("Enter the patta number.");
    try {
      if (!filled.current) startFill();
      if (filled.current) {
        S.busy("Waiting for the eservices form to finish filling…");
        await filled.current;
      }
      let res;
      if (sid.current) {
        S.busy("Requesting OTP…");
        res = await api(`/api/docs/${kind}/send-otp`, { session_id: sid.current, mobile_no: mob });
      } else {
        S.busy("Opening eservices.tn.gov.in and requesting OTP… (up to a minute)");
        res = await api(`/api/docs/${kind}/start-search`, body(mob));
        sid.current = res.session_id;
      }
      otpAsked(mob, res);
    } catch (e) {
      if (/session expired|not found/i.test(e.message) && sid.current) {
        // old eservices session was closed: start over once
        sid.current = null;
        filled.current = null;
        try {
          S.busy("The earlier eservices session had closed. Opening a new one and requesting the OTP…");
          const res = await api(`/api/docs/${kind}/start-search`, body(mob));
          sid.current = res.session_id;
          otpAsked(mob, res);
          return;
        } catch (e2) {
          e = e2;
        }
      }
      sid.current = null;
      filled.current = null;
      S.err(e.message);
    }
  };

  const onOtpGo = async () => {
    const otp = vref.current.otp.trim();
    if (!isOtp(otp)) return S.err("Enter the OTP.");
    S.busy(isFmb ? "Submitting OTP and downloading the FMB sketch…" : "Submitting OTP and reading the record…");
    try {
      const r = await api(`/api/docs/${kind}/submit-otp`, { session_id: sid.current, otp_text: otp });
      if (alive.current) setOtpShown(false);
      if (r.status !== "success") return S.err(r.message || "No record found. Start again.");
      S.ok(`Fetched from eservices.tn.gov.in · ${new Date().toLocaleString()}`);
      rememberSub(p, vref.current.sub);
      const when = new Date().toISOString();
      const store = useStore.getState();
      if (isAreg) {
        store.setFact(p, "areg", aregFact(r, when));
        if (alive.current) setResult({ r, sid: sid.current });
        if (forReport && useStore.getState().chain) {
          S.rich({ kind: "next", text: "A-Register read. Next step…" });
          timer.current = setTimeout(() => advance(), 1200);
        }
        return;
      }
      store.setFact(p, isFmb ? "fmb" : "patta", isFmb ? fmbFact(r, when) : pattaFact(r, when));
      if (alive.current) setResult({ r, sid: sid.current });
      if (forReport && !isFmb && useStore.getState().chain) {
        S.rich({ kind: "next", text: "Patta read. Next step…" });
        timer.current = setTimeout(() => advance(), 900);
      }
    } catch (e) {
      S.err(e.message);
    }
  };

  // dialog opened: check the fetcher, fill the form, and (land report) send the OTP to the saved number
  useEffect(() => {
    if (started.current || !p) return;
    started.current = true; // once, even under StrictMode's double effect
    checkFetcher()
      .then(() => (alive.current ? startFill() : null))
      .then((okFill) => {
        if (forReport && okFill === true && isMobile(vref.current.mobile)) onGo();
      })
      .catch((e) => S.err(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return {
    ...{ isFmb, isAreg, surveyOnly, st, rich },
    ...{ vals, setV, changeProps, otpShown, goLabel, result },
    ...{ otpInput, onGo, startFill, onOtpGo, onPickSub },
  };
}
