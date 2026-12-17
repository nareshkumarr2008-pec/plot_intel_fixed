import { Icon } from "../bodies/ui/Icon.jsx";
import { Tag } from "../bodies/ui/Tag.jsx";
import { PRIORITY, prioritised } from "../logic/stepPriority.js";

export function NextSteps({ steps }) {
  return (
    <section className="rsec">
      <div className="sh">
        <div className="si">
          <Icon n="arrow" />
        </div>
        <div className="st">
          <div className="eyebrow">Before you pay</div>
          <h2>
            Recommended <em>next steps</em>
          </h2>
        </div>
      </div>
      <div className="sc">
        <ol className="steps" id="rSteps">
          {prioritised(steps).map(({ text, priority }, i) => (
            <li key={i} data-priority={priority || undefined}>
              <span>
                {priority ? (
                  <>
                    <Tag cls={PRIORITY[priority].cls}>
                      {PRIORITY[priority].label} · {PRIORITY[priority].hint}
                    </Tag>{" "}
                  </>
                ) : null}
                {text}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
