// "Other possible matches" links (#eAlt): each one re-selects zone/district/SRO/village.
import { Fragment } from "react";

export default function EcAlts({ alts, onPick }) {
  return (
    <div id="eAlt">
      {alts.length > 0 && (
        <div className="dhint">
          Other possible matches:{" "}
          {alts.map((m, i) => (
            <Fragment key={i}>
              {i > 0 && " · "}
              <a
                href="#"
                className="ealt"
                onClick={(ev) => {
                  ev.preventDefault();
                  onPick(m);
                }}
              >
                {m.village} · {m.sro} SRO
              </a>
            </Fragment>
          ))}
        </div>
      )}
    </div>
  );
}
