// The one-line hint under the registration office selects.
export default function EcHint({ hint, mode }) {
  return (
    <div className="dhint" id="eHint">
      {hint.kind === "default" &&
        (mode === "ask"
          ? "Choose Auto-detect (Automation) above to fill automatically, or select Zone, Registration district, SRO and Village manually."
          : "SRO is the Sub-Registrar Office. It is often not the one named after the taluk.")}
      {hint.kind === "manual" && "Manual selection: pick Zone, Registration district, SRO and Village, then press Get captcha."}
      {hint.kind === "found" && (
        <>
          Registered at <b>{hint.found.sro}</b> SRO ({hint.found.district}) as “{hint.found.village}”. Check this before
          searching.
        </>
      )}
      {hint.kind === "nomatch" && nomatchText(hint)}
    </div>
  );
}

function nomatchText(hint) {
  const a = hint.auto || {};
  if (a.v && !hint.hasAlts) {
    return (
      <>
        Auto-selected <b>{hint.sro}</b> SRO → “{hint.village}”. You can change any dropdown above if needed.
      </>
    );
  }
  if (a.s) {
    return (
      <>
        Couldn't find this village in the SRO lists — auto-selected <b>{hint.sro}</b> SRO. Pick the village (or another
        SRO) above.
      </>
    );
  }
  if (a.d) {
    return (
      <>
        Couldn't find this village in the SRO lists — auto-selected <b>{hint.dist}</b>. Pick the SRO, then the village.
      </>
    );
  }
  return "Couldn't find this village in the SRO lists. Pick Zone, Registration district, SRO, then the village.";
}
