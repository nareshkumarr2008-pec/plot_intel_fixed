import { Card } from "../../bodies/ui/Card.jsx";
import { Kv } from "../../bodies/ui/Kv.jsx";
import { StatusTag } from "../StatusTag.jsx";
import { localBodyName } from "../../logic/offices.js";
import { planningAuthority } from "../../logic/approvals.js";

const ASK = [
  "Layout approval: the DTCP or CMDA approval letter and the approved layout plan with your plot number on it",
  "The local body's approval of the layout (panchayat or municipal resolution)",
  "The TNRERA registration number, for a layout or building over 500 sq m or with more than 8 plots or flats",
  "For a building: the building permit with the approved plan, and the completion certificate",
];

function Projects({ A }) {
  if (!A.projects?.length) return <>None in these registers{A.village_projects ? ` (${A.village_projects} in the village)` : ""}</>;
  return (
    <ul className="locitems">
      {A.projects.map((x) => (
        <li key={x.number}>
          <b>{x.number}</b> {x.title} <small>({x.kind}, {x.date}; names S.No. {x.surveys.join(", ")})</small>
          {x.approval ? <div className="small">{x.approval}</div> : null}
        </li>
      ))}
      {A.more_projects ? <li>and {A.more_projects} more</li> : null}
    </ul>
  );
}

/** Planning authority, TNRERA registrations naming the survey, and the approvals to ask the seller for. */
export function ApprovalsCard({ p, c }) {
  const A = p.approvals,
    auth = planningAuthority(p);
  return (
    <Card ic="doc" title="Approvals" sub="Planning authority and TNRERA registrations" badge={<StatusTag c={c} />}>
      <Kv
        rows={[
          [
            "Planning authority",
            auth ? (
              <>
                {auth.name}
                {auth.office ? `: ${auth.office}` : ""} <small>{auth.basis}</small>
              </>
            ) : (
              "Not known: ask the taluk office"
            ),
          ],
          ["Local body", localBodyName(p)],
          ["RERA registrations naming this survey", A?.status === "ok" ? <Projects A={A} /> : "Not checked"],
        ]}
      />
      <p className="lbl">Ask the seller for</p>
      <ul className="locitems">
        {ASK.map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
      <div className="src">
        {c.source}
        {A?.dataset_date ? ` · as of ${A.dataset_date}` : ""} · CMDA's approval lists give no survey numbers, so they are
        not matched · the approvals themselves are not verified here
      </div>
    </Card>
  );
}
