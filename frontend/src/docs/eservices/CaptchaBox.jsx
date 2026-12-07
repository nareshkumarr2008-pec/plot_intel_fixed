// Post-OTP arithmetic captcha box shown by the new eservices.tn.gov.in ViewChitta form.
export default function EservicesCaptchaBox({ img, value, onChange, inputRef, onSubmit }) {
  return (
    <div id="xCapBox" className="drow" style={img ? undefined : { display: "none" }}>
      {img && <img id="xCap" src={`data:image/png;base64,${img}`} alt="Captcha image" style={{ height: 48, border: "1px solid var(--line)" }} />}
      <label>
        Captcha
        <input
          id="xCapTxt"
          ref={inputRef}
          autoComplete="off"
          inputMode="numeric"
          placeholder="Enter numeric answer"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onSubmit();
          }}
        />
      </label>
      <button type="button" className="dbtn" id="xCapGo" onClick={onSubmit}>
        Submit
      </button>
    </div>
  );
}
