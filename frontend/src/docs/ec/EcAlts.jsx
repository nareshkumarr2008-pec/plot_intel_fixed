// "Other possible matches": each one selects that zone, district, SRO and village instead.
export default function EcAlts({ alts, onPick }) {
  return (
    <div id="eAlt">
      {alts.length > 0 && (
        <div className="ec-alts">
          <div className="ec-alts-lbl">Other possible matches:</div>
          <div className="ec-alts-list">
            {alts.map((m, i) => (
              <button
                key={`${m.sro_code}-${m.village_code}-${i}`}
                type="button"
                className="ec-alt-btn ealt"
                onClick={() => onPick(m)}
              >
                {m.village} · {m.sro} SRO
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
