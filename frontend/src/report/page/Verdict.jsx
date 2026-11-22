import { Icon } from "../bodies/ui/Icon.jsx";
import { verdictClass } from "../logic.js";

// The verdict banner: headline + summary (rule wording, or the AI's when it arrived).
export function Verdict({ level, headline, summary }) {
  return (
    <section className={`verdict ${verdictClass(level)}`}>
      <div className="vi">
        <Icon n={level === "LOW" ? "check" : "alert"} />
      </div>
      <div>
        <div className="eyebrow">Verdict</div>
        <h2 id="rHead">{headline}</h2>
        <p id="rSum">{summary}</p>
        <div className="m">
          Automated report from government records. It has not been reviewed or signed by an advocate.
        </div>
      </div>
    </section>
  );
}
