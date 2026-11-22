// The one-line hint under the selects (#eHint).
export default function EcHint({ hint }) {
  return (
    <div className="dhint" id="eHint">
      {hint.kind === "default" && "SRO = registration office. It is often not the one named after the taluk."}
      {hint.kind === "found" && (
        <>
          Registered at <b>{hint.found.sro}</b> SRO ({hint.found.district}) as “{hint.found.village}”. Check before
          searching.
        </>
      )}
      {hint.kind === "nomatch" && "Couldn't find this village in the SRO lists. Pick the SRO, then the village."}
    </div>
  );
}
