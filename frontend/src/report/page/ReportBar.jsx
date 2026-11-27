import { Icon } from "../bodies/ui/Icon.jsx";

// Top bar: brand, AI summary status chip, theme toggle, print button (hidden in print).
export function ReportBar({ aiCls, aiText, aiTitle, theme, onToggleTheme, onPrint }) {
  return (
    <div className="rbar noprint">
      <div className="brand">
        Plot<span className="slash">Choice</span>
      </div>
      <span id="rAi" className={aiCls} title={aiTitle}>
        <Icon n="spark" /> {aiText}
      </span>
      {/* Theme toggle hidden: the report is light-only for now (see page/initialTheme.js). To bring it back:
      <button
        type="button"
        className="circle"
        id="rTheme"
        aria-pressed={theme === "dark"}
        aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
        onClick={onToggleTheme}
      >
        <Icon n="sun" />
      </button>
      */}
      <button type="button" className="btn btn-blue" onClick={onPrint || ((e) => e.currentTarget.ownerDocument.defaultView.print())}>
        <Icon n="down" />
        Download PDF
      </button>
    </div>
  );
}
