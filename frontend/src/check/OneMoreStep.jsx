// A record that would finish more checks: what it is, why it matters, where it comes from, and a button that opens
// the existing dialog for it (the same dialog the map page uses).
import { STEP_TEXT } from "../report/logic/buyerSections.js";

export default function OneMoreStep({ step, onGet, disabled = false }) {
  const t = STEP_TEXT[step];
  if (!t) return null;
  return (
    <li className="one-more" data-step={step}>
      <p className="one-more-k">One more step</p>
      <h3>{t.title}</h3>
      <p>{t.why}</p>
      <p className="one-more-needs">{t.needs}</p>
      <button type="button" className="rs-btn" onClick={() => onGet(step)} disabled={disabled}>
        Get it now
      </button>
    </li>
  );
}
