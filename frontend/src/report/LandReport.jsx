// The land-report preview modal (was LandReport.modal()/open()/close() in legacy/report.js).
//
// The report is a complete page of its own. It is rendered into an <iframe> (so report.css cannot leak into the
// map page and vice versa) with a React portal. "Open in new window" copies the iframe's serialized document into
// window.open; "Download PDF" calls print() on the iframe window.
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useStore } from "../store/useStore.js";
import { Icon } from "./bodies.jsx";
import { score, summaryRequest, summaryErrorMessage } from "./logic.js";
import ReportPage, { initialTheme, reportTitle } from "./ReportPage.jsx";
import css from "../styles/reportCssText.js"; // report.css is split into parts; this joins them for the iframe

const EXTRA_CSS = "\nhtml,body{margin:0;background:#f5f3ee}#landReport{display:block}body.inModal #landReport .rbar{display:none}";

const escHtml = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** Skeleton document of the iframe: the report CSS inlined, legacy body classes, an empty body for the portal. */
export function frameDocument(docTitle) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><base href="${escHtml(location.origin)}/">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>${escHtml(docTitle)}</title>
<style>${css}${EXTRA_CSS}</style></head><body class="reportOpen inModal"></body></html>`;
}

// Static snapshot (new window): there is no React there, so the theme toggle and the print button are wired by this
// small inline script, exactly like the legacy page did. The "Download PDF" button of the report bar is shown there.
const SNAPSHOT_SCRIPT = `(function(){var r=document.getElementById("landReport"),b=document.getElementById("rTheme");
function set(t){r.dataset.theme=t;if(b){b.setAttribute("aria-pressed",t==="dark");b.setAttribute("aria-label",t==="dark"?"Switch to light theme":"Switch to dark theme");}}
set(r.dataset.theme);if(b)b.onclick=function(){var t=r.dataset.theme==="dark"?"light":"dark";set(t);try{localStorage.setItem("ff-atlas-theme",t)}catch(e){}};
var p=document.querySelector(".rbar .btn-blue");if(p)p.onclick=function(){window.print()};})();`;

/** Serialized report document with the `inModal` class removed and the inline script added (legacy snapshot()). */
export function snapshot(doc) {
  if (!doc || !doc.documentElement) return "";
  const root = doc.documentElement.cloneNode(true);
  const body = root.querySelector("body");
  if (!body) return "";
  body.classList.remove("inModal");
  const sc = doc.createElement("script");
  sc.textContent = SNAPSHOT_SCRIPT;
  body.appendChild(sc);
  return "<!doctype html>\n" + root.outerHTML;
}

const keyDocs = new WeakSet();
let seq = 0;
const ids = new WeakMap();
const idOf = (o) => {
  if (!ids.has(o)) ids.set(o, ++seq);
  return ids.get(o);
};

function ReportModal({ report }) {
  const { parcel: p, facts } = report;
  const [now] = useState(() => new Date()); // date and LV-<date>-<id> are fixed for this open
  const title = reportTitle(p);
  const docTitle = `PlotChoice – Land report – ${title}`;
  const frameRef = useRef(null);
  const [body, setBody] = useState(null); // iframe <body>, once loaded
  const [ai, setAi] = useState(null); // null | {j} | {error}
  const [srcDoc] = useState(() => frameDocument(docTitle));
  const titleTimer = useRef(null);
  const oldTitle = useRef(null);

  const close = useCallback(() => useStore.getState().setReport(null), []);

  // page scroll lock (body.rmOpen) + Esc on the map page
  useEffect(() => {
    document.body.classList.add("rmOpen");
    const onKey = (e) => {
      if (e.key === "Escape") close();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.classList.remove("rmOpen");
      document.removeEventListener("keydown", onKey);
    };
  }, [close]);

  // Write the skeleton (report CSS, legacy body classes) into the iframe document and use its <body> as the portal
  // target; Esc inside the iframe closes too. Runs on mount and on every iframe load event, because some browsers
  // replace the initial about:blank document once after insertion (then the skeleton is written again).
  const prepare = useCallback(() => {
    const doc = frameRef.current?.contentDocument;
    if (!doc) return;
    if (!doc.body || !doc.body.classList.contains("reportOpen")) {
      doc.open();
      doc.write(srcDoc);
      doc.close();
    }
    if (!doc.body) return;
    if (!keyDocs.has(doc)) {
      keyDocs.add(doc);
      doc.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape") close();
      });
    }
    setBody(doc.body);
  }, [close, srcDoc]);
  useEffect(() => {
    prepare();
  }, [prepare]);

  // AI summary: cancelled when the report is closed (unmount) or replaced by another one (new key -> new mount)
  useEffect(() => {
    const ac = new AbortController();
    (async () => {
      try {
        const r = await fetch("/api/docs/report/summary", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(summaryRequest(p, facts || {}, score(p, facts || {}))),
          signal: ac.signal,
        });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(summaryErrorMessage(r.status, j));
        if (!ac.signal.aborted) setAi({ j });
      } catch (e) {
        if (ac.signal.aborted) return;
        setAi({ error: e.message });
      }
    })();
    return () => ac.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // restore the tab title after printing even when the modal closes within the 1 s
  useEffect(
    () => () => {
      if (titleTimer.current) {
        clearTimeout(titleTimer.current);
        if (oldTitle.current !== null) document.title = oldTitle.current;
      }
    },
    [],
  );

  const openWindow = () => {
    const html = snapshot(frameRef.current?.contentDocument);
    if (!html) return;
    const w = window.open("", "_blank");
    if (!w) {
      alert("The browser blocked the new window. Allow pop-ups for this page and try again.");
      return;
    }
    w.document.open();
    w.document.write(html);
    w.document.close();
  };

  const downloadPdf = () => {
    const fw = frameRef.current?.contentWindow;
    if (!fw) return;
    const old = document.title;
    oldTitle.current = old;
    document.title = docTitle; // Chrome suggests this as the PDF file name
    fw.focus();
    fw.print();
    clearTimeout(titleTimer.current);
    titleTimer.current = setTimeout(() => {
      document.title = old;
      titleTimer.current = null;
    }, 1000);
  };

  const aiCls = ai?.j ? "rm-ai done" : ai ? "rm-ai off" : "rm-ai";
  const aiText = ai?.j ? `Summary written by ${ai.j.written_by}` : ai ? "AI summary unavailable – standard wording" : "AI is writing the summary…";

  return (
    <div
      id="rModal"
      style={{ display: "flex" }}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="rm-box" role="dialog" aria-modal="true" aria-labelledby="rmTitle">
        <div className="rm-head">
          <div className="rm-t">
            <div className="rm-brand">
              Plot<span>Choice</span>
            </div>
            <div className="rm-sub">
              <span className="rm-eb">Land report</span> <span id="rmTitle">{title}</span>
            </div>
          </div>
          <span className={aiCls} id="rmAi" title={ai?.error}>
            <Icon n="spark" /> {aiText}
          </span>
          <button type="button" className="rm-btn line" id="rmOpen" onClick={openWindow}>
            <Icon n="open" />
            Open in new window
          </button>
          <button type="button" className="rm-btn blue" id="rmPdf" onClick={downloadPdf}>
            <Icon n="down" />
            Download PDF
          </button>
          <button type="button" className="rm-x" id="rmClose" aria-label="Close" onClick={close}>
            <Icon n="close" />
          </button>
        </div>
        <iframe id="rmFrame" title="Land report preview" ref={frameRef} onLoad={prepare} />
      </div>
      {body ? createPortal(<ReportPage parcel={p} facts={facts} now={now} ai={ai} />, body) : null}
    </div>
  );
}

export default function LandReportHost() {
  const report = useStore((s) => s.report);
  if (!report) return null;
  // one mount per open: a new report object (reopen / another plot) resets the iframe, the clock and the AI request
  return <ReportModal key={idOf(report)} report={report} />;
}

export { initialTheme };
