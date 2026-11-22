// Parity tests (vs legacy/report.js) for the record-based bodies: A-Register, guideline value, Waqf, ownership.
import { render, cleanup } from "@testing-library/react";
import { AregBody, GvBody, WaqfBody, OwnershipBody } from "../bodies.jsx";
import { L, same, plotBase } from "./legacyKit.js";

afterEach(cleanup);

describe("AregBody", () => {
  const cases = {
    none: {},
    privateLand: { areg: { source: "areg", when: "2025-03-04", land: { verdict: "private", labels: [], flags: [] } } },
    restricted: {
      areg: {
        source: "tslr",
        when: "2025-03-04",
        land: { verdict: "restricted", labels: ["கோவில்", "Lake"], flags: ["temple", "other"] },
      },
    },
    unknownVerdict: { areg: { when: "bad-date", land: { verdict: "x" } } },
    noLand: { areg: { when: null } },
  };
  for (const [name, f] of Object.entries(cases))
    it(name, () => same(L.aregBody(f), <AregBody f={f} />));
  it("restricted texts", () => {
    const { container } = render(<AregBody f={cases.restricted} />);
    expect(container.querySelector(".alert.bad").textContent).toContain("Classified as கோவில்.");
    expect(container.textContent).toContain("TSLR extract (town land)");
    expect(container.textContent).toContain("Restricted land");
  });
});

describe("GvBody", () => {
  const cases = {
    none: [plotBase, {}],
    tnreginet: [
      plotBase,
      {
        guideline: {
          status: "success",
          exact_subdiv: false,
          source: "tnreginet",
          best: {
            value_british: "Rs. 1,200 per sq.ft",
            value_metric: "Rs. 12,917 per sq.m",
            classification: "Dry",
            effective_from: "2023-04-01",
            survey: "12/3A",
          },
          stamp_duty_pct: 5,
          reg_fee_pct: 1,
        },
      },
    ],
    tngisOnly: [plotBase, { tngis: { guideline: "₹ 500/ sq ft" } }],
    tngisUnparsable: [plotBase, { tngis: { guideline: "n/a" } }],
    noArea: [{ ...plotBase, area_sqm: 0 }, { tngis: { guideline: "Rs.2000 per acre" } }],
  };
  for (const [name, [p, f]] of Object.entries(cases)) it(name, () => same(L.gvBody(p, f), <GvBody p={p} f={f} />));
  it("estimate text", () => {
    const { container } = render(<GvBody p={plotBase} f={{ tngis: { guideline: "₹ 500/ sq ft" } }} />);
    expect(container.textContent).toContain("Estimated value of the plot");
    expect(container.textContent).toContain("Stamp duty (7%)");
    expect(container.textContent).toContain("Registration fee (2%)");
  });
});

describe("WaqfBody", () => {
  const searched = { village: "Vil", survey_no: "12", sub_division: "3" };
  const base = { institutions_checked: 3, institutions_found: 4, scope: "taluk", land_rows_read: 120, source: "TNWB", when: "2025-05-06" };
  const cases = {
    none: {},
    waqf: {
      waqf: {
        ...base,
        status: "waqf",
        searched,
        matches: [{ waqf_name_en: "Masjid", waqf_id: 7, village: "Vil", survey: "12", subdiv: "3", extent: "1 acre" }],
      },
    },
    check: {
      waqf: {
        ...base,
        status: "check",
        capped: true,
        searched: { village: "Vil", survey_no: "12" },
        check: [{ waqf_name: "தர்கா", waqf_id: 8, town: "T", survey: "12", why: "different sub-division" }, { waqf_id: 9, survey: "1" }],
      },
    },
    clear: { waqf: { ...base, status: "clear" } },
    odd: { waqf: { ...base, status: "weird", searched } },
  };
  for (const [name, f] of Object.entries(cases)) it(name, () => same(L.waqfBody(f), <WaqfBody f={f} />));
});

describe("OwnershipBody", () => {
  const sale = (extra) => ({ nature: "Sale", doc_no: "100/2020", date: "2020-01-01", executant: "Raman", claimant: "Kumar Selvam", ...extra });
  const cases = {
    nothing: {},
    pattaOnly: { patta: { fields: { "Owner(s)": "Kumar" } } },
    pattaUnread: { patta: { fields: {} } },
    ecNoTransfers: { ec: {}, loans: { entries: [{ kind: "loan", nature: "Mortgage" }] } },
    ecNamesNotRead: { ec: {}, loans: { entries: [{ nature: "Sale", doc_no: "1" }] } },
    match: { patta: { fields: { "Owner(s)": "Thiru Kumar" } }, ec: {}, loans: { entries: [sale()] } },
    mismatch: {
      patta: { fields: { "Owner(s)": "Arun Prakash" } },
      ec: {},
      loans: { entries: [sale({ doc_no: "1" }), sale({ doc_no: "2", date: "2022-02-02", executant: undefined, claimant: "Kumar <S>" })] },
    },
    ecOnlyNamed: { ec: {}, loans: { entries: [sale({ executant: "", claimant: "" , nature: "Gift settlement" })] } },
  };
  for (const [name, f] of Object.entries(cases)) it(name, () => same(L.ownershipBody(f), <OwnershipBody f={f} />));
  it("mismatch shows the alert and the chain", () => {
    const { container } = render(<OwnershipBody f={cases.mismatch} />);
    expect(container.querySelector(".alert.bad").textContent).toContain("Owner mismatch.");
    expect(container.querySelectorAll("table.tb tr").length).toBe(3);
    expect(container.querySelector("h4").textContent).toBe("Ownership chain from the EC");
  });
});
