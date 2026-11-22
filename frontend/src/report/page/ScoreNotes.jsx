// Under the score bars: how complete the score is, and any hard-stop rule that raised the level.
export function ScoreNotes({ sc }) {
  return (
    <div className="m" id="scoreNotes">
      <p>
        <b>
          Score based on {sc.checksDone} of {sc.checksTotal} checks.
        </b>
        {sc.incomplete
          ? " It is incomplete: checks that were not done add risk points, and the real result may be better or worse once they are done."
          : ""}
      </p>
      {sc.hardStops.length > 0 && (
        <p>
          <b>Level set by a hard-stop rule:</b> {sc.hardStops.map((s) => s.label).join("; ")}.
          {sc.level !== sc.baseLevel ? ` The points alone would give ${sc.baseLevel}.` : ""}
        </p>
      )}
    </div>
  );
}
