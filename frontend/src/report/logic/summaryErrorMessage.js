/** Error message the legacy threw for a non-OK response: `detail` when it is a string, else "HTTP <status>". */
export const summaryErrorMessage = (status, j) =>
  typeof j?.detail === "string" ? j.detail : `HTTP ${status}`;
