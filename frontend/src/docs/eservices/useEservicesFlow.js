// State machine of the Patta / FMB / A-Register dialog: fill the form in the background, ask for the OTP,
// submit it, save the record to the plot's facts and (land report) go on to the next step.
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api.js";
import { fmtWhen } from "../../lib/format.js";
import { useStore } from "../../store/useStore.js";
import { checkFetcher, rememberSub } from "../shared.jsx";
import { advance } from "../chain.js";
import {
  eservicesBody,
  parseSubdivs,
  isMobile,
  isOtp,
  maskMobile,
  isCoreChennaiUrban,
  aregFact,
  fmbFact,
  pattaFact,
} from "../eservices.logic.js";
import { saveMobile } from "./savedMobile.js";
import { useEserviceStatus } from "./useEserviceStatus.js";
import { useEserviceInputs } from "./useEserviceInputs.js";

export function useEservicesFlow({ p, kind, forReport }) {
  const isFmb = kind === "fmb",
    isAreg = kind === "areg",
    surveyOnly = isFmb || isAreg;

  const { st, rich, S, alive } = useEserviceStatus();
  const sid = useRef(null);
  const filled = useRef(null); // promise of any active form fill
  const fillSeq = useRef(0); // a newer fill makes older answers stale
  const [otpShown, setOtpShown] = useState(false);
  const [locking, setLocking] = useState(false);
  const [captchaImg, setCaptchaImg] = useState("");
  const [captchaText, setCaptchaText] = useState("");
  const [goLabel, setGoLabel] = useState("Get OTP");
  const [humanVerify, setHumanVerify] = useState(false);
  const [result, setResult] = useState(null); // {r, sid}

  const pollTimer = useRef(null);
  const pollSeq = useRef(0);
  const pollingRef = useRef(false);

  const stopPoll = () => {
    pollSeq.current += 1;
    pollingRef.current = false;
    clearTimeout(pollTimer.current);
    pollTimer.current = null;
    if (alive.current) setHumanVerify(false);
  };

  const cancelSession = (oldSid) => {
    if (!oldSid || kind !== "patta") return;
    api(`/api/docs/${kind}/cancel`, { session_id: oldSid }).catch(() => {});
  };

  const resetPortalSession = () => {
    stopPoll();
    cancelSession(sid.current);
    sid.current = null;
    filled.current = null;
    setOtpShown(false);
    setCaptchaImg("");
    setCaptchaText("");
    setGoLabel("Get OTP");
  };

  const { vals, vref, setV, changeProps } = useEserviceInputs(p, () => {
    if (forReport) startFill();
    else resetPortalSession();
  });

  const started = useRef(false);
  const timer = useRef(null);
  const otpInput = useRef(null);
  const capInput = useRef(null);
  const [otpFocus, setOtpFocus] = useState(0);
  const [capFocus, setCapFocus] = useState(0);

  useEffect(() => () => {
    clearTimeout(timer.current);
    clearTimeout(pollTimer.current);
    pollSeq.current += 1;
    if (pollingRef.current && sid.current && kind === "patta") {
      api(`/api/docs/${kind}/cancel`, { session_id: sid.current }).catch(() => {});
    }
    pollingRef.current = false;
  }, []); // closing the dialog stops timers and polling
  useEffect(() => {
    if (otpFocus) otpInput.current?.focus();
  }, [otpFocus]);
  useEffect(() => {
    if (capFocus) capInput.current?.focus();
  }, [capFocus]);

  const body = (mob = "") => eservicesBody(kind, p, surveyOnly ? { ...vref.current, by: "survey" } : vref.current, mob);
  const by = () => (surveyOnly ? "survey" : vref.current.by);

  const otpAsked = (mob, r = {}) => {
    S.clear();
    setOtpShown(true);
    setGoLabel("Resend OTP");
    setOtpFocus((n) => n + 1);
    S.rich({ kind: "otp", who: maskMobile(mob), r });
  };

  const offerSubdivs = (msg) => {
    if (/urban town-survey|Core Chennai taluks/i.test(msg)) {
      showUrbanRedirect(msg);
      return;
    }
    const list = parseSubdivs(msg);
    if (!list.length) return;
    S.rich({ kind: "subdivs", survey: vref.current.survey, list });
  };
  const showUrbanRedirect = (msg = "") =>
    S.rich({
      kind: "urban",
      taluk: p.taluk,
      msg,
      onOpen: (target) => useStore.getState().openDialog(target, forReport ? { forReport: true } : {}),
    });
  const onPickSub = (v) => {
    setV("sub", v);
    startFill();
  };

  const startHumanVerifyPoll = (sessionId, mob = "") => {
    if (!sessionId) return;
    stopPoll();
    const mySeq = pollSeq.current;
    pollingRef.current = true;
    if (alive.current) {
      setHumanVerify(true);
      setLocking(false);
    }
    S.busy("Patta details filled. Complete 'I'm a human' in the opened browser window…");

    const tick = async () => {
      if (!alive.current || mySeq !== pollSeq.current) return;
      try {
        const r = await api(`/api/docs/${kind}/poll`, { session_id: sessionId });
        if (!alive.current || mySeq !== pollSeq.current) return;
        if (r.status === "waiting") {
          pollTimer.current = setTimeout(tick, 1200);
          return;
        }
        pollingRef.current = false;
        setHumanVerify(false);
        setLocking(false);
        if (r.status === "filled") {
          S.ok(r.message || "Human verification complete. Enter your mobile number and press Get OTP.");
          return;
        }
        if (r.status === "otp_sent") {
          otpAsked(mob || vref.current.mobile.trim(), r);
          return;
        }
        if (r.status === "captcha") {
          setCaptchaImg(r.captcha_image_base64 || "");
          setCaptchaText("");
          setCapFocus((n) => n + 1);
          S.ok(r.message || "Enter the captcha value shown above and click Submit.");
          return;
        }
        if (r.status === "success") {
          finishSuccess(r);
          return;
        }
        sid.current = null;
        filled.current = null;
        setGoLabel("Get OTP");
        S.err(r.message || "Verification did not complete.");
      } catch (e) {
        if (!alive.current || mySeq !== pollSeq.current) return;
        pollingRef.current = false;
        setHumanVerify(false);
        setLocking(false);
        sid.current = null;
        filled.current = null;
        setGoLabel("Get OTP");
        S.err(e.message);
      }
    };
    pollTimer.current = setTimeout(tick, 1000);
  };

  // The form is filled on eservices straight away; only Get OTP needs the mobile number.
  const startFill = () => {
    if (!p.district || !p.taluk || !p.village) {
      S.err("This plot has no district, taluk or village on the map.");
      return null;
    }
    if (isCoreChennaiUrban(p)) {
      showUrbanRedirect();
      return null;
    }
    if (by() === "survey" && !vref.current.survey.trim()) return null;
    stopPoll();
    cancelSession(sid.current);
    sid.current = null;
    setCaptchaImg("");
    setCaptchaText("");
    setOtpShown(false);
    const mine = ++fillSeq.current;
    const stale = () => mine !== fillSeq.current;
    S.busy("Opening eservices.tn.gov.in and choosing the district, taluk and village. Type your mobile number meanwhile.");
    const pr = api(`/api/docs/${kind}/start-search`, body())
      .then((r) => {
        if (stale()) return filled.current;
        sid.current = r.session_id;
        if (r.status === "human_verify") {
          startHumanVerifyPoll(r.session_id);
          return false;
        }
        S.ok("The eservices form is filled. Enter your mobile number and press Get OTP.");
        return true;
      })
      .catch((e) => {
        if (stale()) return filled.current;
        S.err(e.message);
        filled.current = null;
        offerSubdivs(e.message);
        return false;
      });
    filled.current = pr;
    return pr;
  };

  const onFillAndVerify = async () => {
    if (!p.district || !p.taluk || !p.village) return S.err("This plot has no district, taluk or village on the map.");
    if (isCoreChennaiUrban(p)) return showUrbanRedirect();
    if (by() === "survey" && !vref.current.survey.trim()) return S.err("Enter the survey number.");
    if (by() === "patta" && !vref.current.patta.trim()) return S.err("Enter the patta number.");
    const mob = vref.current.mobile.trim();
    if (mob && !isMobile(mob)) return S.err("Enter a 10-digit mobile number, or leave it blank.");
    if (mob) saveMobile(mob);
    stopPoll();
    cancelSession(sid.current);
    sid.current = null;
    filled.current = null;
    if (alive.current) setLocking(true);
    S.busy("Opening eservices.tn.gov.in and filling Patta details…");
    try {
      const res = await api(`/api/docs/${kind}/start-search`, body(mob));
      sid.current = res.session_id;
      if (res.status === "human_verify") {
        startHumanVerifyPoll(res.session_id, mob);
        return;
      }
      if (res.status === "otp_sent") {
        otpAsked(mob, res);
        return;
      }
      S.ok("The eservices form is filled. Enter your mobile number and press Get OTP.");
    } catch (e) {
      sid.current = null;
      S.err(e.message);
      offerSubdivs(e.message);
    } finally {
      if (alive.current && !pollingRef.current) setLocking(false);
    }
  };

  const onGo = async () => {
    const mob = vref.current.mobile.trim();
    if (!isMobile(mob)) return S.err("Enter a 10-digit mobile number.");
    saveMobile(mob);
    if (by() === "survey" && !vref.current.survey.trim()) return S.err("Enter the survey number.");
    if (by() === "patta" && !vref.current.patta.trim()) return S.err("Enter the patta number.");
    if (alive.current) setLocking(true);
    try {
      if (filled.current && !sid.current) {
        S.busy("Waiting for the eservices form to be filled…");
        await filled.current;
      }
      let res;
      if (sid.current) {
        S.busy("Requesting OTP…");
        res = await api(`/api/docs/${kind}/send-otp`, { session_id: sid.current, mobile_no: mob });
      } else {
        S.busy("Opening eservices.tn.gov.in and requesting the OTP. This can take a minute.");
        res = await api(`/api/docs/${kind}/start-search`, body(mob));
        sid.current = res.session_id;
      }
      if (res.status === "human_verify") {
        startHumanVerifyPoll(sid.current, mob);
        return;
      }
      otpAsked(mob, res);
    } catch (e) {
      if (/session.*expired|not found/i.test(e.message) && sid.current) {
        // the portal closed the earlier session: start over once
        sid.current = null;
        filled.current = null;
        try {
          S.busy("The earlier eservices session has closed. Opening a new one and requesting the OTP…");
          const res = await api(`/api/docs/${kind}/start-search`, body(mob));
          sid.current = res.session_id;
          if (res.status === "human_verify") {
            startHumanVerifyPoll(sid.current, mob);
            return;
          }
          otpAsked(mob, res);
          return;
        } catch (e2) {
          e = e2;
        }
      }
      sid.current = null;
      filled.current = null;
      S.err(e.message);
      offerSubdivs(e.message);
    } finally {
      if (alive.current && !pollingRef.current) setLocking(false);
    }
  };

  const finishSuccess = (r) => {
    S.ok(`Fetched from eservices.tn.gov.in · ${fmtWhen()}`);
    rememberSub(p, vref.current.sub);
    const when = new Date().toISOString();
    const store = useStore.getState();
    if (isAreg) {
      store.setFact(p, "areg", aregFact(r, when, sid.current));
      if (alive.current) setResult({ r, sid: sid.current });
      if (forReport && useStore.getState().chain) {
        S.rich({ kind: "next", text: "A-Register read. Opening the next step…" });
        timer.current = setTimeout(() => advance(), 1200);
      }
      return;
    }
    store.setFact(p, isFmb ? "fmb" : "patta", isFmb ? fmbFact(r, when) : pattaFact(r, when, sid.current));
    if (alive.current) setResult({ r, sid: sid.current });
    if (forReport && !isFmb && useStore.getState().chain) {
      S.rich({ kind: "next", text: "Patta read. Opening the next step…" });
      timer.current = setTimeout(() => advance(), 900);
    }
  };

  const onOtpGo = async () => {
    const otp = vref.current.otp.trim();
    if (!isOtp(otp)) return S.err("Enter the OTP.");
    if (alive.current) setLocking(true);
    S.busy(isFmb ? "Submitting OTP and downloading the FMB sketch…" : "Submitting OTP and reading the record…");
    try {
      const r = await api(`/api/docs/${kind}/submit-otp`, { session_id: sid.current, otp_text: otp });
      if (alive.current) setOtpShown(false);
      if (r.status === "captcha") {
        if (alive.current) {
          setCaptchaImg(r.captcha_image_base64 || "");
          setCaptchaText("");
          setCapFocus((n) => n + 1);
        }
        S.ok(r.message || "OTP verified. Enter the captcha value shown above and click Submit.");
        return;
      }
      if (r.status !== "success") {
        sid.current = null;
        filled.current = null;
        if (alive.current) setGoLabel("Get OTP");
        return S.err(r.message || "No record found. Start again.");
      }
      finishSuccess(r);
    } catch (e) {
      sid.current = null;
      filled.current = null;
      if (alive.current) setGoLabel("Get OTP");
      S.err(e.message);
    } finally {
      if (alive.current) setLocking(false);
    }
  };

  const onCaptchaGo = async () => {
    const cap = captchaText.trim();
    if (!cap) return S.err("Enter the captcha value.");
    if (alive.current) setLocking(true);
    S.busy("Submitting captcha and reading the record…");
    try {
      const r = await api(`/api/docs/${kind}/submit-captcha`, { session_id: sid.current, captcha_text: cap });
      if (r.status === "captcha") {
        if (alive.current) {
          setCaptchaImg(r.captcha_image_base64 || "");
          setCaptchaText("");
          setCapFocus((n) => n + 1);
        }
        return S.err(r.message || "Captcha incorrect. Try again.");
      }
      if (alive.current) setCaptchaImg("");
      if (r.status !== "success") {
        sid.current = null;
        filled.current = null;
        if (alive.current) setGoLabel("Get OTP");
        return S.err(r.message || "No record found. Start again.");
      }
      finishSuccess(r);
    } catch (e) {
      if (alive.current) {
        setCaptchaImg("");
        setGoLabel("Get OTP");
      }
      sid.current = null;
      filled.current = null;
      S.err(e.message);
    } finally {
      if (alive.current) setLocking(false);
    }
  };

  const onRefresh = () => {
    stopPoll();
    cancelSession(sid.current);
    sid.current = null;
    filled.current = null;
    setV("otp", "");
    setOtpShown(false);
    setCaptchaImg("");
    setCaptchaText("");
    setGoLabel("Get OTP");
    setResult(null);
    startFill();
  };

  // on open: pre-fill plot details cleanly; only auto-launch eservices Playwright session in land-report automation mode
  useEffect(() => {
    if (started.current || !p) return;
    started.current = true; // once, even under StrictMode's double effect
    if (isCoreChennaiUrban(p)) {
      showUrbanRedirect();
      return;
    }
    checkFetcher()
      .then(() => {
        if (!alive.current) return null;
        if (forReport) return startFill();
        S.ok("Plot details loaded. Review survey, sub-division or patta number, enter your 10-digit mobile number, and press Get OTP.");
        return null;
      })
      .then((okFill) => {
        if (forReport && okFill === true && isMobile(vref.current.mobile)) onGo();
      })
      .catch((e) => S.err(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const urbanOnly = isCoreChennaiUrban(p) || rich?.kind === "urban";
  return {
    ...{ isFmb, isAreg, surveyOnly, urbanOnly, st, rich, humanVerify },
    ...{ vals, setV, changeProps, otpShown, locking, captchaImg, captchaText, setCaptchaText, goLabel, result },
    ...{ otpInput, capInput, onGo, onFillAndVerify, onRefresh, startFill, resetPortalSession, onOtpGo, onCaptchaGo, onPickSub },
  };
}
