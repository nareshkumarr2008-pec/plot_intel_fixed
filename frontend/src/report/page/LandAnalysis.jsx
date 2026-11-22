import { Icon } from "../bodies/ui/Icon.jsx";
import { verdictClass } from "../logic.js";
import { T } from "./T.jsx";
import { Toc } from "./Toc.jsx";

// "Land analysis": risk-level / passed / open tags and the "To confirm" list.
export function LandAnalysis({ level, clearCount, openCount, toConfirm }) {
  return (
    <section className="rsec">
      <div className="sh">
        <div className="si">
          <Icon n="spark" />
        </div>
        <div className="st">
          <div className="eyebrow">What the records show</div>
          <h2>
            Land <em>analysis</em>
          </h2>
        </div>
        <div className="sb">
          {T(level + " risk", verdictClass(level))}
          {T(clearCount + " passed")}
          {T(openCount + " open", "warn")}
        </div>
      </div>
      <div className="sc">
        <h4>
          To confirm{" "}
          <span className="cnt" id="rTocN">
            {toConfirm.length}
          </span>
        </h4>
        <div id="rToc">
          <Toc items={toConfirm} />
        </div>
      </div>
    </section>
  );
}
