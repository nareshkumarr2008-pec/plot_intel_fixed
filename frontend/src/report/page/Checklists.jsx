import { ChecklistColumn } from "./ChecklistColumn.jsx";

// "Checked and clear" next to "Still open".
export function Checklists({ clear, open }) {
  return (
    <section className="rsec">
      <div className="two">
        <ChecklistColumn title="Checked and clear" cls="ok" icon="check" items={clear} />
        <ChecklistColumn title="Still open" cls="no" icon="alert" items={open} />
      </div>
    </section>
  );
}
