// Planning authority and TNRERA registrations for a plot, from the plot info (map server, approvals.py).
import { localBodyName } from "./offices.js";

const NAMES = { DTCP: "DTCP", CMDA: "CMDA", LPA: "Local planning authority" };

/**
 * The planning authority a layout or building on this plot goes to, as { name, office, basis }, or null:
 * from the approvals of the RERA-registered projects in the village when there are any, else from the local body.
 */
export function planningAuthority(p) {
  const A = p.approvals?.authority;
  if (A) {
    const both = A.bodies?.CMDA && A.bodies?.DTCP;
    return {
      name: both ? "CMDA or DTCP" : NAMES[A.body] || A.body,
      office: A.office && A.office !== A.body ? A.office : "",
      basis: both
        ? `Projects in ${p.village} were approved by both (CMDA ${A.bodies.CMDA}, DTCP ${A.bodies.DTCP}); ask CMDA whether this survey is in its area`
        : `From the approvals of ${A.of === 1 ? "the RERA-registered project" : `${A.of} RERA-registered projects`} in ${p.village}`,
    };
  }
  const L = p.local_body;
  if (L?.status === "ok" && L.kind === "corporation" && /chennai/i.test(L.name))
    return { name: "CMDA", office: "", basis: `The plot is in ${localBodyName(p)}` };
  if (L && L.status !== "not_loaded" && L.cumta === false)
    return {
      name: "DTCP",
      office: "the district Town and Country Planning office",
      basis: "The plot is outside the Chennai metropolitan (CUMTA) area",
    };
  if (L?.cumta)
    return {
      name: "CMDA or DTCP",
      office: "",
      basis: "Inside the CUMTA area, both are planning authorities for different villages; ask CMDA whether this one is in its area",
    };
  return null;
}

/** "DTCP (Deputy Director, T&CP, Kancheepuram District)" */
export const authorityText = (a) => (a ? `${a.name}${a.office ? ` (${a.office})` : ""}` : "");
