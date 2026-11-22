import { Icon } from "../bodies/ui/Icon.jsx";

// One column of the checked-and-clear / still-open lists. items: [[title, detail], ...]
export function ChecklistColumn({ title, cls, icon, items }) {
  return (
    <div>
      <h4>
        {title} <span className="cnt">{items.length}</span>
      </h4>
      <ul className={cls}>
        {items.map(([a, b], i) => (
          <li key={i}>
            <Icon n={icon} />
            <div>
              <b>{a}</b>
              <span>{b}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
