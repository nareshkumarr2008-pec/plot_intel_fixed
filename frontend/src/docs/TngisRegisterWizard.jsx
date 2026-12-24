// Interactive 3-step Tamil Nilam (TNGIS GI Viewer) New User registration wizard inside PlotChoice.
import { useEffect, useState } from "react";
import { api } from "../lib/api.js";
import { useLifetime } from "./useLifetime.js";

const TITLES = [
  ["Mr", "Mr."],
  ["Mrs", "Mrs."],
  ["Ms", "Ms."],
  ["Dr", "Dr."],
  ["Shri", "Shri"],
  ["Smt", "Smt"],
];
const RELATIONS = ["S/O", "D/O", "C/O"];
const GENDERS = [
  ["male", "Male"],
  ["female", "Female"],
  ["transgender", "Transgender"],
];

const PWD_RULE_MSG =
  "Password must be 8–32 characters and include uppercase, lowercase, number, and a special character.";

function validPassword(p) {
  return (
    p.length >= 8 &&
    p.length <= 32 &&
    /[A-Z]/.test(p) &&
    /[a-z]/.test(p) &&
    /[0-9]/.test(p) &&
    /[!@#$%^&*(),.?":{}|<>]/.test(p)
  );
}

export default function TngisRegisterWizard({ onRegistered, onSwitchExisting }) {
  const { mounted: alive } = useLifetime();
  const [step, setStep] = useState(1); // 1 | 2 | 3 | 4 (done)
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  // Step 1: Personal details
  const [title, setTitle] = useState("");
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [relation, setRelation] = useState("S/O");
  const [guardian, setGuardian] = useState("");
  const [gender, setGender] = useState("male");
  const [capImg, setCapImg] = useState("");
  const [capText, setCapText] = useState("");

  // Step 2: Address details
  const [country, setCountry] = useState("India");
  const [plotDoorNo, setPlotDoorNo] = useState("");
  const [buildingStreet, setBuildingStreet] = useState("");
  const [address1, setAddress1] = useState("");
  const [address2, setAddress2] = useState("");
  const [area, setArea] = useState("");
  const [locality, setLocality] = useState("");

  // Step 3: Account + Mobile OTP
  const [mobile, setMobile] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otp, setOtp] = useState("");
  const [mobileVerified, setMobileVerified] = useState(false);
  const [email, setEmail] = useState("");
  const [email2, setEmail2] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");

  const startWizard = async () => {
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const r = await api("/api/docs/tngis/register/start", {});
      if (!alive.current) return;
      setCapImg(r.captcha_image_base64 || "");
      setCapText("");
      setStep(1);
    } catch (e) {
      if (alive.current) setErr(e.message || "Could not start Tamil Nilam registration.");
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  useEffect(() => {
    startWizard();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshCap = async () => {
    setBusy(true);
    setErr("");
    try {
      const r = await api("/api/docs/tngis/register/captcha", {});
      if (!alive.current) return;
      setCapImg(r.captcha_image_base64 || "");
      setCapText("");
    } catch (e) {
      if (alive.current) setErr(e.message || "Could not refresh captcha.");
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const submitStep1 = async (e) => {
    e.preventDefault();
    if (!title) return setErr("Select a Title.");
    if (fullName.trim().length < 2) return setErr("Enter your Full Name.");
    if (!dob) return setErr("Enter your Date of Birth.");
    if (guardian.trim().length < 2) return setErr("Enter Father / Mother / Guardian Name.");
    if (!capText.trim()) return setErr("Enter the captcha shown.");
    setBusy(true);
    setErr("");
    try {
      const r = await api("/api/docs/tngis/register/step1", {
        title,
        full_name: fullName.trim(),
        dob,
        relation_type: relation,
        guardian_name: guardian.trim(),
        gender,
        captcha_text: capText.trim(),
      });
      if (!alive.current) return;
      if (r.status === "step2") {
        setStep(2);
      } else {
        if (r.captcha_image_base64) setCapImg(r.captcha_image_base64);
        setCapText("");
        setErr(r.message || "Step 1 failed. Check the fields and captcha.");
      }
    } catch (e2) {
      if (alive.current) setErr(e2.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const submitStep2 = async (e) => {
    e.preventDefault();
    if (!plotDoorNo.trim() || !buildingStreet.trim() || !address1.trim()) {
      return setErr("Plot/Door No, Building/Street, and Address 1 are required.");
    }
    setBusy(true);
    setErr("");
    try {
      const r = await api("/api/docs/tngis/register/step2", {
        country,
        plot_door_no: plotDoorNo.trim(),
        building_street: buildingStreet.trim(),
        address_1: address1.trim(),
        address_2: address2.trim(),
        area: area.trim(),
        locality: locality.trim(),
      });
      if (!alive.current) return;
      if (r.status === "step3") setStep(3);
      else setErr(r.message || "Step 2 failed. Check your address details.");
    } catch (e2) {
      if (alive.current) setErr(e2.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const goBack = async () => {
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const r = await api("/api/docs/tngis/register/back", {});
      if (!alive.current) return;
      if (r.captcha_image_base64) {
        setCapImg(r.captcha_image_base64);
        setCapText("");
      }
      setStep(r.step || Math.max(1, step - 1));
    } catch {
      if (alive.current) setStep(Math.max(1, step - 1));
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const sendOtp = async () => {
    const m = mobile.trim();
    if (!/^[6-9]\d{9}$/.test(m)) {
      return setErr("Enter a valid 10-digit Indian mobile number (starting with 6–9).");
    }
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const r = await api("/api/docs/tngis/register/send-otp", { mobile: m });
      if (!alive.current) return;
      if (r.status === "otp_sent") {
        setOtpSent(true);
        setOtp("");
        setOk(r.message || `OTP sent to ${m}.`);
      } else {
        setErr(r.message || "Failed to send OTP.");
      }
    } catch (e2) {
      if (alive.current) setErr(e2.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const verifyOtp = async () => {
    const c = otp.trim();
    if (!/^\d{6}$/.test(c)) return setErr("Enter the 6-digit OTP.");
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const r = await api("/api/docs/tngis/register/verify-otp", { otp: c });
      if (!alive.current) return;
      if (r.status === "verified") {
        setMobileVerified(true);
        setOtpSent(false);
        setOk("Mobile number verified.");
      } else {
        setErr(r.message || "Invalid OTP.");
      }
    } catch (e2) {
      if (alive.current) setErr(e2.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const submitStep3 = async (e) => {
    e.preventDefault();
    const m = mobile.trim();
    const em = email.trim();
    if (!mobileVerified) return setErr("Verify your mobile number with OTP first.");
    if (!em || em !== email2.trim()) return setErr("Enter matching email addresses.");
    if (!validPassword(password)) return setErr(PWD_RULE_MSG);
    if (password !== password2) return setErr("Passwords do not match.");
    setBusy(true);
    setErr("");
    setOk("");
    try {
      const r = await api("/api/docs/tngis/register/complete", {
        mobile: m,
        email: em,
        password,
      });
      if (!alive.current) return;
      if (r.status === "registered") {
        setStep(4);
        setOk("Account created on Tamil Nilam – GI Viewer.");
      } else {
        setErr(r.message || "Registration failed. Please check your details.");
      }
    } catch (e2) {
      if (alive.current) setErr(e2.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  return (
    <div id="tngisRegisterForm" style={{ marginTop: 12 }}>
      <div className="reg-stepper" aria-label="Registration steps">
        {[
          [1, "1. Personal Details"],
          [2, "2. Address Details"],
          [3, "3. Account & OTP"],
        ].map(([n, lbl]) => (
          <span key={n} className={`reg-step-pill${step === n ? " active" : step > n ? " done" : ""}`}>
            {lbl}
          </span>
        ))}
      </div>

      {step === 1 && (
        <form onSubmit={submitStep1} style={{ marginTop: 10 }}>
          <div className="dgrid2">
            <label>
              Title
              <select id="regTitle" value={title} onChange={(e) => setTitle(e.target.value)} disabled={busy}>
                <option value="">Select title</option>
                {TITLES.map(([val, lbl]) => (
                  <option key={val} value={val}>
                    {lbl}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Full Name
              <input
                id="regFullName"
                placeholder="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                disabled={busy}
              />
            </label>
            <label>
              Date of Birth
              <input
                id="regDob"
                type="date"
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                disabled={busy}
              />
            </label>
            <label>
              Father / Mother / Guardian Name
              <input
                id="regGuardian"
                placeholder="Guardian Name"
                value={guardian}
                onChange={(e) => setGuardian(e.target.value)}
                disabled={busy}
              />
            </label>
          </div>

          <div className="drow" style={{ marginTop: 8 }}>
            <span className="dhint">Relation Type:</span>
            {RELATIONS.map((rel) => (
              <button
                key={rel}
                type="button"
                data-reg-rel={rel}
                className={`dbtn ${relation === rel ? "" : "ghost"}`}
                style={{ marginTop: 0, padding: "4px 10px" }}
                onClick={() => setRelation(rel)}
                disabled={busy}
              >
                {rel}
              </button>
            ))}
          </div>

          <div className="drow" style={{ marginTop: 8 }}>
            <span className="dhint">Gender:</span>
            {GENDERS.map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                data-reg-gender={val}
                className={`dbtn ${gender === val ? "" : "ghost"}`}
                style={{ marginTop: 0, padding: "4px 10px" }}
                onClick={() => setGender(val)}
                disabled={busy}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div className="drow" style={{ marginTop: 10 }}>
            {capImg ? (
              <img src={capImg} alt="Registration captcha" className="capimg" id="regCaptchaImg" />
            ) : (
              <span className="dhint">{busy ? "Loading Tamil Nilam registration form…" : "Captcha not loaded yet."}</span>
            )}
            <button type="button" id="regRefreshCap" className="linkbtn dhint" onClick={capImg ? refreshCap : startWizard} disabled={busy}>
              {capImg ? "Refresh captcha" : "Load form"}
            </button>
            <label style={{ minWidth: 160 }}>
              Captcha
              <input
                id="regCapInput"
                autoComplete="off"
                placeholder="Enter captcha"
                value={capText}
                onChange={(e) => setCapText(e.target.value)}
                disabled={busy || !capImg}
              />
            </label>
            <button type="submit" id="regStep1Go" className="dbtn" style={{ marginTop: 16 }} disabled={busy || !capImg}>
              {busy ? "Checking…" : "Next →"}
            </button>
          </div>
        </form>
      )}

      {step === 2 && (
        <form onSubmit={submitStep2} style={{ marginTop: 10 }}>
          <div className="dgrid2">
            <label>
              Country
              <select id="regCountry" value={country} onChange={(e) => setCountry(e.target.value)} disabled={busy}>
                <option value="India">India</option>
              </select>
            </label>
            <label>
              Plot / Door No *
              <input id="regPlot" placeholder="Plot / Door No" value={plotDoorNo} onChange={(e) => setPlotDoorNo(e.target.value)} disabled={busy} />
            </label>
            <label>
              Building / Street *
              <input id="regBuilding" placeholder="Building / Street" value={buildingStreet} onChange={(e) => setBuildingStreet(e.target.value)} disabled={busy} />
            </label>
            <label>
              Address 1 *
              <input id="regAddr1" placeholder="Address Line 1" value={address1} onChange={(e) => setAddress1(e.target.value)} disabled={busy} />
            </label>
            <label>
              Address 2
              <input id="regAddr2" placeholder="Address Line 2 (optional)" value={address2} onChange={(e) => setAddress2(e.target.value)} disabled={busy} />
            </label>
            <label>
              Area
              <input id="regArea" placeholder="Area (optional)" value={area} onChange={(e) => setArea(e.target.value)} disabled={busy} />
            </label>
            <label>
              Locality
              <input id="regLocality" placeholder="Locality (optional)" value={locality} onChange={(e) => setLocality(e.target.value)} disabled={busy} />
            </label>
          </div>
          <div className="drow" style={{ marginTop: 10 }}>
            <button type="button" id="regStep2Back" className="dbtn ghost" onClick={goBack} disabled={busy}>
              ← Back
            </button>
            <button type="submit" id="regStep2Go" className="dbtn" disabled={busy}>
              {busy ? "Saving…" : "Next →"}
            </button>
          </div>
        </form>
      )}

      {step === 3 && (
        <form onSubmit={submitStep3} style={{ marginTop: 10 }}>
          <div className="drow" style={{ alignItems: "flex-end" }}>
            <label style={{ flex: "1 1 200px" }}>
              Mobile Number *
              <input
                id="regMob"
                type="tel"
                inputMode="numeric"
                maxLength={10}
                placeholder="10-digit mobile"
                value={mobile}
                onChange={(e) => {
                  setMobile(e.target.value);
                  setMobileVerified(false);
                  setOtpSent(false);
                }}
                disabled={busy}
              />
            </label>
            {mobileVerified ? (
              <span className="dok" id="regMobVerified" style={{ paddingBottom: 8 }}>
                Verified ✓
              </span>
            ) : (
              <button type="button" id="regSendOtp" className="dbtn ghost" onClick={sendOtp} disabled={busy}>
                {busy ? "Sending…" : "Verify mobile (Send OTP)"}
              </button>
            )}
          </div>

          {otpSent && !mobileVerified && (
            <div className="drow" style={{ marginTop: 8, alignItems: "flex-end" }}>
              <label>
                Enter 6-digit OTP
                <input
                  id="regOtp"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="6-digit OTP"
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                  disabled={busy}
                />
              </label>
              <button type="button" id="regVerifyOtp" className="dbtn" onClick={verifyOtp} disabled={busy}>
                {busy ? "Verifying…" : "Verify OTP"}
              </button>
            </div>
          )}

          <div className="dgrid2" style={{ marginTop: 10 }}>
            <label>
              Email *
              <input id="regEmail" type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} disabled={busy} />
            </label>
            <label>
              Re-enter Email *
              <input id="regEmail2" type="email" placeholder="Re-enter Email" value={email2} onChange={(e) => setEmail2(e.target.value)} disabled={busy} />
            </label>
            <label>
              Password *
              <input id="regPwd" type="password" placeholder="Create password" value={password} onChange={(e) => setPassword(e.target.value)} disabled={busy} />
            </label>
            <label>
              Re-enter Password *
              <input id="regPwd2" type="password" placeholder="Re-enter password" value={password2} onChange={(e) => setPassword2(e.target.value)} disabled={busy} />
            </label>
          </div>
          <div className="dhint" style={{ marginTop: 4 }}>{PWD_RULE_MSG}</div>

          <div className="drow" style={{ marginTop: 10 }}>
            <button type="button" id="regStep3Back" className="dbtn ghost" onClick={goBack} disabled={busy}>
              ← Back
            </button>
            <button type="submit" id="regCompleteBtn" className="dbtn" disabled={busy}>
              {busy ? "Creating account…" : "Complete Registration →"}
            </button>
          </div>
        </form>
      )}

      {step === 4 && (
        <div className="rprun" id="regSuccessBox" style={{ marginTop: 10 }}>
          <b>Registration Successful</b>
          <div className="dhint" style={{ marginTop: 4 }}>
            Your Tamil Nilam account ({mobile}) has been created. Sign in now to enter the captcha once and unlock Patta &amp; FMB.
          </div>
          <div className="drow" style={{ marginTop: 10 }}>
            <button
              type="button"
              id="regSignInNow"
              className="dbtn"
              onClick={() => onRegistered(mobile.trim(), password)}
            >
              Sign in with this account →
            </button>
            <button type="button" className="dbtn ghost" onClick={onSwitchExisting}>
              Existing User
            </button>
          </div>
        </div>
      )}

      {err && (
        <div className="dstatus" style={{ marginTop: 8 }}>
          <span className="derr" id="regErr">{err}</span>
        </div>
      )}
      {ok && !err && (
        <div className="dstatus" style={{ marginTop: 8 }}>
          <span className="dok">{ok}</span>
        </div>
      )}
    </div>
  );
}
