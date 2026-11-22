import { SCORE_RULES } from "../logic/scoreConfig.js";

// The full scoring rules, so a reader can see exactly how the number was reached.
export function ScoreRules() {
  return (
    <section id="scoreRules">
      <h3>How this score is calculated</h3>
      <p className="m">The score is computed by fixed rules from the records above. The AI does not set or change it.</p>
      <ul>
        {SCORE_RULES.map((r) => (
          <li key={r.name}>
            <b>{r.name}.</b> {r.text}
          </li>
        ))}
      </ul>
    </section>
  );
}
