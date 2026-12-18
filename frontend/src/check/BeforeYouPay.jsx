// "Before you pay": what to ask for or confirm before an advance, as a list the buyer can tick off on the spot.
import { useState } from "react";

export default function BeforeYouPay({ items }) {
  const [ticked, setTicked] = useState(() => new Set());
  if (!items.length) return null;
  const toggle = (id) =>
    setTicked((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  return (
    <section className="rs-section before-pay" aria-labelledby="beforePayTitle">
      <h2 id="beforePayTitle">Before you pay</h2>
      <ul>
        {items.map((it) => (
          <li key={it.id + it.text}>
            <label>
              <input type="checkbox" checked={ticked.has(it.id + it.text)} onChange={() => toggle(it.id + it.text)} />
              <span>{it.text}</span>
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}
