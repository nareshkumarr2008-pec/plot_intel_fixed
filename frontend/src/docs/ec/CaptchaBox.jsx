// The TNREGINET captcha image, its input and Submit. Hidden, not unmounted, until a captcha arrives. `idPrefix`
// keeps the ids apart when a second search (another office) shows its own captcha.
export default function CaptchaBox({ cap, setCap, inputRef, onSubmit, idPrefix = "e" }) {
  return (
    <div id={`${idPrefix}CapBox`} style={{ display: cap.visible ? "" : "none" }} className="drow">
      {cap.img && <img id={`${idPrefix}Cap`} alt="Captcha image" src={"data:image/png;base64," + cap.img} />}
      <label>
        Captcha
        <input
          id={`${idPrefix}CapTxt`}
          ref={inputRef}
          autoComplete="off"
          value={cap.text}
          onChange={(e) => setCap((c) => ({ ...c, text: e.target.value }))}
          onKeyDown={(e) => e.key === "Enter" && onSubmit()}
        />
      </label>
      <button type="button" className="dbtn" id={`${idPrefix}CapGo`} onClick={onSubmit}>
        Submit
      </button>
    </div>
  );
}
