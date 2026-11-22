/** Legacy: the Patta lists other surveys than this plot's (boolean; legacy value was only used for truthiness). */
export const pattaSurveyMismatch = (patta, p) =>
  !!(
    (patta.surveys || []).length &&
    !patta.surveys.some(
      (x) => String(x).split("/")[0].trim().toUpperCase() === String(p.survey_no).trim().toUpperCase(),
    )
  );
