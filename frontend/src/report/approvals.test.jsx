// Approvals: the planning authority (from RERA approvals in the village, else from the local body), the TNRERA
// registrations naming the survey, the check, the card, the next step and the facts for the summary service.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { BUILTIN_CHECKS as CHECKS } from "./logic/checkDefs.js";
import { planningAuthority, authorityText } from "./logic/approvals.js";
import { notCovered } from "./logic/checks.js";
import * as L from "./logic.js";
import { plot } from "./logic/testFixtures.js";

afterEach(cleanup);

const NOW = new Date("2026-12-16T10:00:00Z");
const DTCP = { body: "DTCP", office: "Deputy Director, T&CP, Kancheepuram District", count: 5, of: 8, bodies: { DTCP: 8 } };
const layout = {
  number: "TNRERA/1/LO/2966/2026",
  title: "PADAPPAI ANANDA VANAM",
  kind: "Layout",
  date: "23-03-2026",
  approval: "The Deputy Director, T&CP, Kancheepuram District has approved the layout No. 71/2026.",
  surveys: ["30/1A1A", "30/1B"],
};
const approvals = (extra = {}) => ({
  status: "ok",
  village_projects: 8,
  projects: [],
  more_projects: 0,
  authority: DTCP,
  source: "TNRERA registers of layouts and buildings (2024 to 2026)",
  dataset_date: "2026-12-07",
  ...extra,
});
const P = (extra = {}) => plot({ village: "Padappai", survey_no: "30", subdiv: "1B", approvals: approvals(), ...extra });
const check = (p) => CHECKS.find((c) => c.id === "approvals").resolve(p, {});

describe("planning authority", () => {
  it("comes from the approvals of the RERA projects in the village", () => {
    const a = planningAuthority(P());
    expect(authorityText(a)).toBe("DTCP (Deputy Director, T&CP, Kancheepuram District)");
    expect(a.basis).toBe("From the approvals of 8 RERA-registered projects in Padappai");
  });
  it("names both when the village has CMDA and DTCP approvals", () => {
    const a = planningAuthority(P({ approvals: approvals({ authority: { ...DTCP, bodies: { DTCP: 3, CMDA: 2 } } }) }));
    expect(a.name).toBe("CMDA or DTCP");
    expect(a.basis).toContain("ask CMDA whether this survey is in its area");
  });
  it("falls back on the local body when the village has no registration", () => {
    const none = approvals({ authority: null, village_projects: 0 });
    const at = (local_body) => planningAuthority(P({ approvals: none, local_body }));
    expect(at({ status: "ok", kind: "corporation", name: "Chennai", cumta: true }).name).toBe("CMDA");
    expect(at({ status: "ok", kind: "village_panchayat", name: "Vilathupatti", cumta: false }).name).toBe("DTCP");
    expect(at({ status: "ok", kind: "village_panchayat", name: "Padappai", cumta: true }).name).toBe("CMDA or DTCP");
    expect(at({ status: "not_loaded" })).toBeNull();
  });
});

describe("approvals check", () => {
  it("a survey named in a registration is a minor point to confirm", () => {
    const r = check(P({ approvals: approvals({ projects: [layout], more_projects: 1 }) }));
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("minor");
    expect(r.finding).toBe(
      "S.No. 30/1B is named in TNRERA registration TNRERA/1/LO/2966/2026 (PADAPPAI ANANDA VANAM, layout) and 1 more registration",
    );
    expect(r.action).toContain("part of it may already be sold as plots");
  });
  it("no registration: confirm with the authority, not a red flag", () => {
    const r = check(P());
    expect(r.status).toBe("confirm");
    expect(r.severity).toBeUndefined();
    expect(r.finding).toBe("No TNRERA registration names S.No. 30/1B in Padappai");
    expect(r.action).toContain("from DTCP (Deputy Director, T&CP, Kancheepuram District)");
  });
  it("without the registers it is not checked, and the approval documents stay in the not-covered list", () => {
    expect(check(P({ approvals: { status: "not_loaded" } })).status).toBe("not_checked");
    const sc = L.score(P(), {});
    expect(notCovered(sc.checks).map((n) => n.label)).toContain(
      "The layout and building approval documents themselves (DTCP, CMDA, local body)",
    );
  });
});

describe("report", () => {
  it("names the planning authority in the approvals step and in the facts, without promoter names", () => {
    const p = P({ approvals: approvals({ projects: [layout] }) });
    const sc = L.score(p, {});
    expect(JSON.stringify(L.ruleText(p, {}, sc))).toContain(
      "(planning authority: DTCP (Deputy Director, T&CP, Kancheepuram District))",
    );
    expect(L.summaryRequest(p, {}, sc).facts.approvals).toEqual({
      planning_authority: "DTCP (Deputy Director, T&CP, Kancheepuram District)",
      authority_basis: "From the approvals of 8 RERA-registered projects in Padappai",
      rera_registrations_naming_this_survey: ["TNRERA/1/LO/2966/2026"],
      approvals_verified: false,
    });
  });
  it("shows the approvals card with the authority, the registration and what to ask for", () => {
    const { container } = render(
      <ReportPage parcel={P({ approvals: approvals({ projects: [layout] }) })} facts={{}} now={NOW} />,
    );
    const card = container.querySelector('[data-sec="approvals"]');
    expect(card.querySelector('[data-check="approvals"]').textContent).toBe("In a RERA project");
    const t = card.textContent;
    expect(t).toContain("DTCP: Deputy Director, T&CP, Kancheepuram District");
    expect(t).toContain("TNRERA/1/LO/2966/2026");
    expect(t).toContain("names S.No. 30/1A1A, 30/1B");
    expect(t).toContain("the approved layout plan with your plot number on it");
    expect(t).toContain("the approvals themselves are not verified here");
  });
});
