import { Icon } from "./Icon.jsx";

// A report section: eyebrow, heading (its last word in the accent colour) and an optional status tag.
export function Card({ ic, title, sub, badge, children }) {
  const w = String(title).split(" "),
    last = w.pop();
  return (
    <section className="rsec">
      <div className="sh">
        <div className="si">
          <Icon n={ic} />
        </div>
        <div className="st">
          {sub ? <div className="eyebrow">{sub}</div> : null}
          <h2>
            {w.join(" ")} <em>{last}</em>
          </h2>
        </div>
        {badge ? <div className="sb">{badge}</div> : null}
      </div>
      <div className="sc">{children}</div>
    </section>
  );
}
