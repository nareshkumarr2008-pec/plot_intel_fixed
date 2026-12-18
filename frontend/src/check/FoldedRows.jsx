// The Clear (and unfillable Not checked) rows of a section, behind one line: "18 checks clear. Show all". The list is
// always in the page, only hidden, so the printed PDF can show it.
import { useId, useState } from "react";
import FindingRow from "./FindingRow.jsx";
import { foldedText } from "../report/logic/buyerSections.js";

export default function FoldedRows({ checks, termFor }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  if (!checks.length) return null;
  return (
    <div className="folded">
      <button type="button" className="folded-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen((x) => !x)}>
        <span>{foldedText(checks)}.</span>
        <span className="folded-action">{open ? "Hide" : "Show all"}</span>
      </button>
      <ul className="findings folded-list" id={id} hidden={!open}>
        {checks.map((c) => (
          <FindingRow key={c.id} check={c} term={termFor(c)} />
        ))}
      </ul>
    </div>
  );
}
