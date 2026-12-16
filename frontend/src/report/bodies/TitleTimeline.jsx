import { heldFor, ownerSince, titleChain } from "../logic/titleChain.js";
import { s } from "./ui/s.js";

// Ownership chain from the EC, oldest first, one timeline per survey. `o` is ownership(f).
export function TitleTimeline({ f, o }) {
  const match = o.match;
  return titleChain(f, o).map(({ survey, events }) => (
    <div className="chain" key={survey}>
      <h4>Ownership chain from the EC{survey ? ` · survey ${survey}` : ""}</h4>
      {events[0]?.executant ? (
        <p className="tn">
          Earliest owner on record: <b>{s(events[0].executant)}</b>
          {events[0].date ? `, before ${s(events[0].date)}` : ""}
        </p>
      ) : null}
      <ol className="tl">
        {events.map((e, i) => (
          <li key={i} className={e.compared ? (match === false ? "cmp bad" : match ? "cmp ok" : "cmp") : ""}>
            <div className="tw">
              {s(e.date) || "Date not read"}
              {e.doc_no ? <small>Doc {s(e.doc_no)}</small> : null}
            </div>
            <div className="td">
              <b>{s(e.nature) || "Transfer"}</b>
              <span>
                {s(e.executant || "Name not read")} → {s(e.claimant || "Name not read")}
              </span>
              {(() => {
                const held = i < events.length - 1 ? heldFor(e, events[i + 1]) : ownerSince(e);
                const bits = [e.extent ? `extent ${s(e.extent)}` : "", held].filter(Boolean);
                return bits.length ? <small className="th">{bits.join(" · ")}</small> : null;
              })()}
              {e.compared ? (
                <span className="tn">
                  {match === false
                    ? "Latest transfer: the buyer differs from the patta owner"
                    : match
                      ? "Latest transfer: the buyer matches the patta owner"
                      : "Latest transfer"}
                </span>
              ) : null}
            </div>
          </li>
        ))}
      </ol>
    </div>
  ));
}
