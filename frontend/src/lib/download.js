// Saving records one by one: file names for the portal PDFs, and "Save as PDF" for a record that came without one.

const clean = (s) =>
  String(s ?? "")
    .trim()
    .replace(/[^\w.-]+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^-+|-+$/g, "");

/** "Patta", plot -> "Patta, survey 374/2, Kovur" (the PDF title and, cleaned, the file name) */
export function docLabel(what, p) {
  const sv = p?.survey_no ? `survey ${p.survey_no}${p.subdiv ? "/" + p.subdiv : ""}` : "";
  return [what, sv, p?.village].filter(Boolean).join(", ");
}

/** "Patta, survey 374/2, Kovur" -> "Patta_survey-374-2_Kovur.pdf" */
export function fileName(label) {
  const base = String(label ?? "")
    .split(",")
    .map(clean)
    .filter(Boolean)
    .join("_");
  return (base || "document") + ".pdf";
}

const esc = (x) =>
  String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const PRINT_CSS = `@page{size:A4;margin:14mm}
body{font:13px/1.5 "IBM Plex Sans Variable",system-ui,sans-serif;color:#111;margin:0}
h1{font-size:20px;margin:0 0 4px}.sub{color:#555;font-size:12px;margin:0 0 16px}
table{border-collapse:collapse;width:100%;margin:0 0 14px}th,td{border:1px solid #bbb;padding:5px 7px;text-align:left;vertical-align:top}
th{background:#f2f2f2;width:32%}`;

/**
 * Print `html` (already-escaped markup, e.g. a rendered record's innerHTML) on its own page, so the person can
 * save it as a PDF. Uses a hidden iframe, removed once the print dialog closes.
 */
export function printHtml(title, html) {
  const fr = document.createElement("iframe");
  fr.setAttribute("aria-hidden", "true");
  fr.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
  document.body.appendChild(fr);
  const d = fr.contentDocument;
  d.open();
  d.write(
    `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(title)}</title><style>${PRINT_CSS}</style></head>` +
      `<body><h1>${esc(title)}</h1><p class="sub">Saved from PlotChoice on ${esc(new Date().toLocaleString("en-IN"))}</p>${html}</body></html>`,
  );
  d.close();
  const w = fr.contentWindow;
  const old = document.title;
  let done = false;
  const cleanup = () => {
    if (done) return;
    done = true;
    document.title = old;
    setTimeout(() => fr.remove(), 0);
  };
  w.addEventListener("afterprint", cleanup);
  document.title = title; // Chrome suggests this as the PDF file name
  w.focus();
  w.print();
}
