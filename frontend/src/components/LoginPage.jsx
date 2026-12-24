// Standalone PlotChoice login page for Tamil Nilam (TNGIS GI Viewer): Existing User sign-in, New User link,
// optional saved .env shortcut, and inline captcha submission.
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { openHomePage, openMapPage } from "../lib/route.js";
import { useStore } from "../store/useStore.js";
import { checkFetcher } from "../docs/shared.jsx";
import { useDocStatus, DocStatus } from "../docs/Modal.jsx";
import { useLifetime } from "../docs/useLifetime.js";
import CaptchaForm from "../docs/parts/CaptchaForm.jsx";
import TngisAuthPanel from "../docs/TngisAuthPanel.jsx";

export default function LoginPage() {
  const st = useDocStatus();
  const { mounted: alive } = useLifetime();
  const capN = useRef(0);
  const [loggedIn, setLoggedIn] = useState(false);
  const [mobileHint, setMobileHint] = useState("");
  const [cap, setCap] = useState(null);
  const [serviceAvailable, setServiceAvailable] = useState(null);

  const showCap = (img) => setCap({ img, n: ++capN.current });

  const refreshStatus = async () => {
    try {
      await checkFetcher();
      if (!alive.current) return;
      setServiceAvailable(true);
      const s = await api("/api/docs/tngis/status");
      if (!alive.current) return;
      setMobileHint(s.mobile_hint || "");
      setLoggedIn(!!s.logged_in);
      useStore.getState().setTngis({ configured: true, loggedIn: !!s.logged_in });
      if (s.logged_in) {
        st.ok(`Signed in to Tamil Nilam – GI Viewer${s.mobile_hint ? ` (${s.mobile_hint})` : ""}.`);
      } else {
        st.clear();
      }
    } catch (e) {
      if (!alive.current) return;
      setServiceAvailable(false);
      st.clear();
      st.err(e.message || "Could not reach the document service.");
    }
  };

  useEffect(() => {
    refreshStatus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const startLogin = async (creds = null) => {
    st.busy("Opening Tamil Nilam – GI Viewer login…");
    try {
      const body = creds ? { mobile: creds.mobile, password: creds.password } : {};
      const r = await api("/api/docs/tngis/login", body);
      if (!alive.current) return;
      if (r.status === "logged_in") {
        setCap(null);
        setLoggedIn(true);
        useStore.getState().setTngis({ configured: true, loggedIn: true });
        st.ok("Signed in to PlotChoice · Tamil Nilam GI Viewer.");
        return;
      }
      st.clear();
      showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const onCaptchaSubmit = async (text) => {
    const t = text.trim();
    if (!t) return st.err("Type the captcha.");
    st.busy("Logging in to Tamil Nilam – GI Viewer…");
    try {
      const r = await api("/api/docs/tngis/submit-login", { captcha_text: t });
      if (!alive.current) return;
      if (r.status !== "logged_in") {
        st.err(r.message || "Login failed.");
        if (r.captcha_image_base64) showCap(r.captcha_image_base64);
        return;
      }
      setCap(null);
      setLoggedIn(true);
      useStore.getState().setTngis({ configured: true, loggedIn: true });
      st.ok("Signed in to PlotChoice · Tamil Nilam GI Viewer. Patta, FMB, and ULPIN are ready.");
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const onNewCaptcha = async () => {
    try {
      const r = await api("/api/docs/tngis/captcha", {});
      if (alive.current) showCap(r.captcha_image_base64);
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const onSwitchAccount = async () => {
    st.busy("Signing out of current session…");
    try {
      await api("/api/docs/tngis/logout", {});
    } catch {
      /* ignore logout errors */
    }
    if (!alive.current) return;
    setCap(null);
    setLoggedIn(false);
    useStore.getState().setTngis({ configured: true, loggedIn: false });
    st.clear();
  };

  return (
    <main className="home login-page" id="loginPage">
      <div className="home-header solo">
        <div className="home-brand-cell">
          <a
            href="#"
            className="home-mark"
            id="loginLogo"
            onClick={(e) => {
              e.preventDefault();
              openHomePage();
            }}
          >
            Plot<span>Choice</span>
          </a>
        </div>
        <div className="home-topbar">
          <h2>PlotChoice · Tamil Nilam Login</h2>
          <div className="home-topbar-actions">
            <button type="button" className="home-tools" id="loginBackHome" onClick={openHomePage}>
              ← Back to Tools
            </button>
            <button type="button" className="home-start" id="loginToMap" onClick={openMapPage}>
              Start on the map →
            </button>
          </div>
        </div>
      </div>

      <section className="login-wrap" aria-label="PlotChoice Tamil Nilam Sign In">
        <div className="login-card inline-tool-panel">
          <h1>Sign in with Tamil Nilam – GI Viewer</h1>
          <p className="home-lead" style={{ marginTop: 6, marginBottom: 16 }}>
            Sign in once here to unlock automatic Patta, Chitta, FMB sketch, A-Register, and ULPIN lookups across
            PlotChoice without repeated OTPs.
          </p>

          {serviceAvailable === false ? (
            <div className="rprun" id="loginServiceUnavailable" role="status" aria-live="polite">
              <b>Document service unavailable</b>
              <div className="dhint" style={{ marginTop: 4 }}>
                Start or restart the PlotChoice document service, then retry the connection.
              </div>
              <div className="drow" style={{ marginTop: 12 }}>
                <button type="button" className="dbtn" id="loginRetryService" onClick={refreshStatus}>
                  Retry connection
                </button>
              </div>
            </div>
          ) : loggedIn ? (
            <div className="rprun" id="loginSignedInBox">
              <b>Active session</b>
              <div className="dhint" style={{ marginTop: 4 }}>
                Connected to Tamil Nilam – GI Viewer{mobileHint ? ` (${mobileHint})` : ""}.
              </div>
              <div className="drow" style={{ marginTop: 12 }}>
                <button type="button" className="dbtn" id="loginContinueHome" onClick={openHomePage}>
                  Continue to Tools
                </button>
                <button type="button" className="dbtn ghost" id="loginContinueMap" onClick={openMapPage}>
                  Open Map
                </button>
                <button type="button" className="dbtn ghost" id="loginSwitchBtn" onClick={onSwitchAccount}>
                  Switch account / New user
                </button>
              </div>
            </div>
          ) : !cap ? (
            <TngisAuthPanel
              onSubmitCreds={(mobile, password) => {
                setMobileHint(`${mobile.slice(0, 2)}••••••${mobile.slice(-2)}`);
                startLogin({ mobile, password });
              }}
            />
          ) : (
            <div>
              <div className="dhint" style={{ marginBottom: 8 }}>
                Enter the captcha below to finish signing in{mobileHint ? ` (${mobileHint})` : ""}.{" "}
                <button type="button" className="linkbtn" id="loginChangeCreds" onClick={onSwitchAccount}>
                  Use another account
                </button>
              </div>
              <CaptchaForm
                key={cap.n}
                img={cap.img}
                label="GI Viewer captcha"
                maxLength={10}
                width={130}
                submitText="Log in"
                onNew={onNewCaptcha}
                onGo={onCaptchaSubmit}
              />
            </div>
          )}

          <div style={{ marginTop: 12 }}>
            <DocStatus status={st} />
          </div>
        </div>
      </section>
    </main>
  );
}
