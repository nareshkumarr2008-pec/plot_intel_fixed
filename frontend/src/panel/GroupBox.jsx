// "Surveys in this report": one land report for several adjoining surveys. While adding, clicks on the map add or
// remove surveys; each listed survey can be shown in the panel or taken out.
import { useMemo } from "react";
import { useStore, GROUP_MAX } from "../store/useStore.js";
import { blockLayout } from "../report/logic/blockLayout.js";
import { surveyLabel } from "../report/logic/plot.js";
import { fmtIN } from "../lib/format.js";

const SQFT_PER_SQM = 10.7639;

/** the warnings shown under the list: surveys that touch no other, and more than one village */
export function groupWarnings(group) {
  const L = blockLayout(group);
  const out = [];
  if (!L.mapped) out.push("A survey has no outline on the map, so the block could not be checked.");
  if (L.apart.length)
    out.push(`${L.apart.map((p) => "S.No. " + surveyLabel(p)).join(", ")} ${L.apart.length > 1 ? "do" : "does"} not touch the other surveys.`);
  if (L.villages.length > 1) out.push(`The surveys are in ${L.villages.length} villages: ${L.villages.join(", ")}.`);
  return out;
}

export default function GroupBox() {
  const parcel = useStore((s) => s.parcel);
  const group = useStore((s) => s.group);
  const adding = useStore((s) => s.adding);
  const warnings = useMemo(() => (group.length > 1 ? groupWarnings(group) : []), [group]);
  const S = useStore.getState;

  if (!group.length && !adding)
    return (
      <div className="grp">
        <button type="button" className="linkbtn" id="grpAdd" onClick={() => S().startAdding()}>
          Add an adjoining survey to this report
        </button>
      </div>
    );

  const sqm = group.reduce((a, p) => a + (p.area_sqm || 0), 0);
  return (
    <div className="grp on" id="grpBox">
      <div className="grp-h">
        <b>Surveys in this report</b> <span className="cnt">{group.length}</span>
        {group.length > 1 ? <small>{fmtIN(sqm * SQFT_PER_SQM)} sq ft in all on the map</small> : null}
      </div>
      <ul className="grp-l">
        {group.map((p) => (
          <li key={p.id} className={p.id === parcel?.id ? "cur" : ""}>
            <button type="button" className="grp-s" data-id={p.id} onClick={() => S().focusSurvey(p.id)}>
              S.No. {surveyLabel(p)}
              <small>{p.village}</small>
            </button>
            {group.length > 1 ? (
              <button
                type="button"
                className="grp-x"
                aria-label={`Take S.No. ${surveyLabel(p)} out of the report`}
                onClick={() => S().toggleInGroup(p)}
              >
                ×
              </button>
            ) : null}
          </li>
        ))}
      </ul>
      {adding ? (
        <div className="dhint" id="grpHint">
          Click the adjoining plots on the map to add them (up to {GROUP_MAX}). Click a plot again to take it out.
        </div>
      ) : null}
      {warnings.map((w) => (
        <div className="grp-w" key={w}>
          {w}
        </div>
      ))}
      <div className="grp-b">
        {adding ? (
          <button type="button" className="dbtn ghost" id="grpDone" onClick={() => S().stopAdding()}>
            Done adding
          </button>
        ) : (
          <button type="button" className="dbtn ghost" id="grpMore" onClick={() => S().startAdding()}>
            Add another survey
          </button>
        )}
        <button type="button" className="linkbtn" id="grpLeave" onClick={() => S().leaveGroup()}>
          Report on this survey only
        </button>
      </div>
    </div>
  );
}
