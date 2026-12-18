import { combinedChain, heldFor, ownerSince, parentDocs, titleChain } from "../logic/titleChain.js";
import { s } from "./ui/s.js";

/** one transfer of a timeline: date and document, then the parties, extent and years held */
function Event({ e, next, last, note, chip }) {
  const held = last ? ownerSince(e) : heldFor(e, next);
  const bits = [e.extent ? `extent ${s(e.extent)}` : "", held].filter(Boolean);
  return (
    <>
      <div className="tw">
        {s(e.date) || "Date not read"}
        {e.doc_no ? <small>Doc {s(e.doc_no)}</small> : null}
        {e.office ? <small>{s(e.office)}</small> : null}
      </div>
      <div className="td">
        <b>{s(e.nature) || "Transfer"}</b>
        {chip ? <small className="tsv">{chip}</small> : null}
        <span>
          {s(e.executant || "Name not read")} → {s(e.claimant || "Name not read")}
        </span>
        {bits.length ? <small className="th">{bits.join(" · ")}</small> : null}
        {note}
      </div>
    </>
  );
}

// Ownership chain from the EC, oldest first, one timeline per survey. `o` is ownership(f). Deeds that name only the
// parent survey (before it was split into sub-divisions) sit under their own heading.
export function TitleTimeline({ f, o }) {
  const match = o.match,
    parent = parentDocs(f),
    own = [f.ec?.survey, f.ec?.subdiv].filter(Boolean).join("/");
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
        {events.map((e, i) => {
          const isParent = parent.has(e.doc_no),
            prevParent = i > 0 && parent.has(events[i - 1].doc_no);
          const head =
            parent.size && (i === 0 || isParent !== prevParent) ? (
              <li className="tl-grp" key={`g${i}`}>
                {isParent
                  ? `Deeds that name only the parent survey${e.surveys?.length ? ` (${e.surveys.join(", ")})` : ""}`
                  : `Deeds that name S.No. ${own || survey}`}
              </li>
            ) : null;
          return [
            head,
            <li key={i} className={e.compared ? (match === false ? "cmp bad" : match ? "cmp ok" : "cmp") : ""}>
              <Event
                e={e}
                next={events[i + 1]}
                last={i === events.length - 1}
                note={
                  e.compared ? (
                    <span className="tn">
                      {match === false
                        ? "Latest transfer: the buyer differs from the patta owner"
                        : match
                          ? "Latest transfer: the buyer matches the patta owner"
                          : "Latest transfer"}
                    </span>
                  ) : null
                }
              />
            </li>,
          ];
        })}
      </ol>
    </div>
  ));
}

/** a report on several surveys: every transfer of all the surveys in one timeline, each marked with its survey */
export function CombinedTimeline({ members }) {
  const events = combinedChain(members);
  if (events.length < 2) return null;
  return (
    <div className="chain" id="blockChain">
      <h4>All transfers across the {members.length} surveys, by date</h4>
      <p className="tn">One seller selling several surveys, or deeds on the same day, show up here side by side.</p>
      <ol className="tl">
        {events.map((e, i) => (
          <li key={i}>
            <Event e={e} next={events[i + 1]} last={false} chip={`S.No. ${e.labels.join(", ")}`} />
          </li>
        ))}
      </ol>
    </div>
  );
}
