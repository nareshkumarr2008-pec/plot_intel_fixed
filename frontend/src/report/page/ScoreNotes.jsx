export function ScoreNotes({ sc }) {
  return (
    <div className="m" id="scoreNotes">
      <p>
        <b>
          {sc.checksDone} of {sc.checksTotal} score parts had their records.
        </b>
        {sc.incomplete
          ? " Parts without a record count as risk, so the result may be better or worse once those records are checked."
          : ""}
      </p>
      {sc.block ? (
        <p>
          <b>Several surveys:</b> each score part takes the survey with the most points, and the level and the verdict
          read the checks of every survey.
        </p>
      ) : null}
      {sc.hardStops.length > 0 && (
        <p>
          <b>Level set by a hard-stop rule:</b> {sc.hardStops.map((s) => s.label).join("; ")}.
          {sc.level !== sc.baseLevel ? ` The points alone would give ${sc.baseLevel}.` : ""}
        </p>
      )}
    </div>
  );
}
