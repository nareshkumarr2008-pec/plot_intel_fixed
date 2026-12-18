// Land acquisition notices from the Tamil Nadu Government Gazette: the check, its card, the summary and the score.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { BUILTIN_CHECKS as CHECKS } from "./logic/checkDefs.js";
import { ACQUISITION_RULE, noticeName } from "./logic/acquisitionCheck.js";
import { freshness, resolveChecks } from "./logic/checks.js";
import { score } from "./logic/score.js";
import { SITE_CHECKS } from "./logic/blockModel.js";
import { BUYER_SECTIONS } from "./logic/buyerSections.js";
import { plot } from "./logic/testFixtures.js";

const NOW = new Date("2026-12-18T10:00:00Z");
afterEach(cleanup);

const SOURCE = "Tamil Nadu Government Gazette, extraordinary issues 2008 to 2026 (1,300 land acquisition issues read)";
const n = (extra = {}) => ({
  act: "RFCTLARR Act 2013",
  sec: "section 11(1)",
  kind: "notice",
  purpose: "Formation of Outer Ring Road",
  no: "VI(1)/12/2025",
  date: "2025-03-04",
  issue: "112",
  url: "https://www.stationeryprinting.tn.gov.in/extraordinary/2025/112_Ex_VI_1.pdf",
  village: "Ambattur",
  taluk: "Ambattur",
  surveys_listed: 14,
  ...extra,
});
const aq = (extra = {}) => ({
  status: "ok",
  named: [],
  village: [],
  village_total: 0,
  unread: [],
  unread_total: 0,
  withdrawal_after: false,
  source: SOURCE,
  years: ["2008", "2026"],
  built: "2026-12-18",
  ...extra,
});
const run = (A, extra = {}) => CHECKS.find((c) => c.id === "acquisition").resolve({ village: "Ambattur", acquisition: A, ...extra }, {});

describe("land acquisition check", () => {
  it("a notice that lists the survey is a hard stop", () => {
    const r = run(aq({ named: [n({ match: "123/2" })] }));
    expect(r.status).toBe("adverse");
    expect(r.severity).toBe("critical");
    expect(r.floor).toBe("HIGH");
    expect(r.finding).toBe(
      "S.No. 123/2 is listed in a land acquisition notice (RFCTLARR Act 2013, section 11(1)) dated 4 Mar 2025 for Formation of Outer Ring Road",
    );
    expect(r.action).toMatch(/^Do not pay\. Ask the Special Tahsildar \(Land Acquisition\) or the Collector's office/);
    expect(r.rule).toBe(ACQUISITION_RULE);
  });
  it("a later withdrawal for the village turns it into a point to confirm", () => {
    const r = run(aq({ named: [n({ match: "123/2" })], withdrawal_after: true }));
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("moderate");
    expect(r.finding).toContain("a later withdrawal notice for Ambattur village may have released it");
  });
  it("other acts carry no RFCTLARR rule", () => {
    expect(run(aq({ named: [n({ match: "123", act: "TN Highways Act 2001", sec: "section 15(1)" })] })).rule).toBe("");
  });
  it("a withdrawal that lists the survey is a minor point", () => {
    const r = run(aq({ named: [n({ match: "123", kind: "withdrawal" })] }));
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("minor");
  });
  it("notices for other surveys of the village name the latest project", () => {
    const r = run(aq({ village: [n()], village_total: 3, unread: [n({ purpose: "" })], unread_total: 1 }));
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("minor");
    expect(r.finding).toBe(
      "Land acquisition in Ambattur village: 3 notices for other surveys and 1 notice whose survey list could not be read, the latest for Formation of Outer Ring Road",
    );
  });
  it("no notice is clear", () => {
    const r = run(aq());
    expect(r.status).toBe("clear");
    expect(r.finding).toBe("No land acquisition notice found for Ambattur village in the state gazette (2008 to 2026)");
  });
  it("without the index it is not checked", () => {
    expect(run({ status: "not_loaded", build: "tools/build_acquisition_notices.py" }).status).toBe("not_checked");
    expect(run(undefined).status).toBe("not_checked");
  });
  it("names a notice", () => {
    expect(noticeName(n({ kind: "declaration", sec: "section 19(1)" }))).toBe(
      "a land acquisition declaration (RFCTLARR Act 2013, section 19(1)) dated 4 Mar 2025",
    );
  });
  it("is a site check in the block report and a build check in the buyer report", () => {
    expect(SITE_CHECKS).toContain("acquisition");
    expect(BUYER_SECTIONS.find((s) => s.id === "build").checks).toContain("acquisition");
  });
});

describe("report page", () => {
  it("a listed survey shows the notice with its gazette link, a hard stop and a summary line", () => {
    const P = plot({ acquisition: aq({ named: [n({ match: "123/2" })], village: [n({ purpose: "Bus stand" })], village_total: 1 }) });
    const { container } = render(<ReportPage parcel={P} facts={{}} now={NOW} />);
    const card = container.querySelector('[data-sec="acquisition"]');
    expect(card.textContent).toContain("Notices that list S.No. 123/2");
    expect(card.textContent).toContain("Formation of Outer Ring Road");
    expect(card.textContent).toContain("Other notices for Ambattur village");
    expect(card.textContent).toContain("Bus stand");
    expect(card.querySelector('a[href$="112_Ex_VI_1.pdf"]').textContent).toBe("No. 112");
    expect(container.textContent).toContain("This survey is listed in a land acquisition notice");
    const checks = resolveChecks(P, {}, NOW);
    expect(score(P, {}, checks).level).toBe("HIGH");
    expect(freshness(checks).find((r) => r.record === "gazette")).toMatchObject({
      name: "Tamil Nadu Government Gazette (land acquisition)",
      at: "2026-12-18",
    });
  });
  it("without the index the card says it is not checked", () => {
    const { container } = render(<ReportPage parcel={plot({ acquisition: { status: "not_loaded" } })} facts={{}} now={NOW} />);
    expect(container.querySelector('[data-sec="acquisition"]').textContent).toContain("not loaded");
  });
});
