// Status line after the OTP was requested.
export default function OtpNotice({ who, r }) {
  return r.otp_confirmed === false ? (
    <>
      <span className="derr">eservices did not confirm that the OTP was sent to {who}.</span> Wait 2–3 minutes. If no
      SMS comes, this number has probably reached eservices' OTP limit for today (it allows only a few OTPs per
      number). Try again later or use another mobile number. An OTP from an earlier search (e.g. the Patta) cannot be
      reused – each one works only for its own search.
    </>
  ) : (
    <>
      {r.otp_message ? `eservices: “${r.otp_message}”. ` : ""}OTP requested for {who}. It can take 1–3 minutes; enter
      it within 5 minutes.
    </>
  );
}
