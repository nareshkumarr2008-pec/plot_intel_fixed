/** Legacy: the EC was searched for another survey than this plot's. */
export const ecSurveyMismatch = (ec, p) =>
  !String(ec.survey)
    .split(/[ ,]+/)
    .filter(Boolean)
    .some(
      (x) => x.split("/")[0].trim().toUpperCase() === String(p.survey_no).trim().toUpperCase(),
    );
