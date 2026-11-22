// The score decides the level; the AI only words it. If the AI text clearly contradicts the level, don't show it.
const REASSURING = /\b(no (significant |major )?(risk|issue|concern|problem)s?|low risk|safe|all clear|clean title|nothing to worry|no red flags?)\b/i;
const ALARMING = /\b(high risk|very risky|dangerous|avoid|do not buy|don't buy|fraud|serious problem)\b/i;

export function contradictsLevel(level, ...texts) {
  const t = texts.filter(Boolean).join(" ");
  if (level === "HIGH" || level === "MEDIUM") return REASSURING.test(t);
  return ALARMING.test(t);
}
