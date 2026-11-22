/** "Survey 12/3, Village" (modal header). */
export const reportTitle = (p) => `Survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""}, ${p.village}`;
