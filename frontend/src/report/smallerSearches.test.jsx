// Smaller searches: the land revenue (kist) on the patta, the tenure and old survey number from the A-Register, and
// the documents registered per year on the EC card.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { pattaExtent, rupees, tenureWords } from "./logic/pattaExtent.js";
import { deedSchedule } from "./logic/deedSchedule.js";
import { ecYears } from "./logic/ecYears.js";
import { EcYears } from "./page/cards/EcYears.jsx";
import { plot } from "./logic/testFixtures.js";

afterEach(cleanup);

const NOW = new Date("2026-12-18T10:00:00Z");
// a row as eservices prints it: survey, sub-division, then extent and tax (theervai) for punjai, nanjai and others
const ESERVICES = ["235", "1B", "0 - 48.50", "1.50", "--", "--", "--", "--", "----", "------"];

describe("kist from the patta", () => {
  it("reads the tax after the extent of this survey's row", () => {
    const patta = { rows: [["புல எண்", "உட்பிரிவு", "புன்செய்"], ESERVICES, ["236", "2", "0 - 10.00", "0.75"]] };
    expect(pattaExtent(patta, { survey_no: "235", subdiv: "1B" })).toEqual({ m2: 4850, text: "0 - 48.50", rows: 1, kist: 1.5 });
    expect(pattaExtent(patta, { survey_no: "236", subdiv: "2" }).kist).toBe(0.75);
  });
  it("reads the Kist column of an uploaded patta and adds the rows of the whole survey", () => {
    const patta = {
      rows: [
        ["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type", "Kist (Rs)"],
        ["148", "1", "0 - 12.00", "Punjai (dry)", "1.25"],
        ["148", "2", "0 - 08.00", "Punjai (dry)", "0.80"],
      ],
    };
    expect(pattaExtent(patta, { survey_no: "148", subdiv: "" }).kist).toBe(2.05);
  });
  it("gives no kist when a row has none", () => {
    const patta = { rows: [["148", "1", "0 - 12.00", "Punjai", "1.25"], ["148", "2", "0 - 08.00", "Punjai"]] };
    expect(pattaExtent(patta, { survey_no: "148", subdiv: "" }).kist).toBeNull();
    expect(pattaExtent({ rows: [["148", "1", "0 - 12.00", "Punjai"]] }, { survey_no: "148", subdiv: "1" }).kist).toBeNull();
  });
  it("writes rupees", () => {
    expect(rupees(1.5)).toBe("₹1.50");
  });
});

describe("tenure", () => {
  it("names the tenure from the A-Register reading", () => {
    expect(tenureWords({ verdict: "private", flags: [] })).toBe("Ryotwari (private land)");
    expect(tenureWords({ verdict: "restricted", flags: ["water_body", "poramboke"] })).toBe("Government (poramboke) land");
    expect(tenureWords({ verdict: "check", flags: ["inam"] })).toMatch(/^Inam/);
    expect(tenureWords({ verdict: "check", flags: ["natham"] })).toBe("Natham (village site)");
    expect(tenureWords({ verdict: "unknown", flags: [] })).toBe("");
    expect(tenureWords(undefined)).toBe("");
  });
});

describe("patta and A-Register cards", () => {
  const p = plot({ survey_no: "235", subdiv: "1B" });
  const patta = { fields: { "Land type": "Punjai" }, surveys: ["235/1B"], rows: [ESERVICES], source: "eservices", when: "2026-12-01" };
  const areg = { when: "2026-12-01", land: { verdict: "private", flags: [], labels: [], old_survey: "62/1" } };
  it("shows the kist and the tenure on the patta card, and the old survey number on the A-Register card", () => {
    const { container } = render(<ReportPage parcel={p} facts={{ patta, areg }} now={NOW} />);
    const t = container.querySelector('[data-sec="patta"]').textContent;
    expect(t).toContain("Land revenue (kist)₹1.50 a year, as assessed on the patta. Ask the seller for the latest kist receipt.");
    expect(t).toContain("TenureRyotwari (private land), from the A-Register");
    expect(container.querySelector('[data-sec="areg"]').textContent).toContain(
      "Old survey number62/1 (the number before the resurvey, used in older deeds)",
    );
  });
  it("leaves the rows out when the records do not give them", () => {
    const { container } = render(
      <ReportPage parcel={p} facts={{ patta: { ...patta, rows: [["235", "1B", "0 - 48.50"]] }, areg: { ...areg, land: { verdict: "unknown" } } }} now={NOW} />,
    );
    expect(container.querySelector('[data-sec="patta"]').textContent).not.toMatch(/Land revenue|Tenure/);
    expect(container.querySelector('[data-sec="areg"]').textContent).not.toContain("Old survey number");
  });
  it("puts the old survey number in the draft deed schedule", () => {
    expect(deedSchedule(p, { patta, areg }).schedule).toContain("comprised in S.No. 235/1B (old S.No. 62/1), measuring 0 - 48.50");
    expect(deedSchedule(p, { patta }).schedule).toContain("comprised in S.No. 235/1B, measuring");
  });
});

describe("documents per year", () => {
  const ec = { from: "2015-01-01", to: "2020-12-31" };
  const entries = [
    { doc_no: "10/2016", date: "10/03/2016" },
    { doc_no: "11/2016", date: "11-Apr-2016" },
    { doc_no: "12/2019", date: "2019-05-01" },
    { doc_no: "13/2018" },                     // no date: the document number's year
    { doc_no: "unknown", date: "" },
  ];
  it("counts each year of the EC period, empty years included", () => {
    const Y = ecYears(ec, entries);
    expect(Y.bars.map((b) => b.year)).toEqual([2015, 2016, 2017, 2018, 2019, 2020]);
    expect(Y.bars.map((b) => b.n)).toEqual([0, 2, 0, 1, 1, 0]);
    expect(Y.max).toBe(2);
    expect(Y.peak).toEqual({ year: 2016, n: 2 });
    expect(Y.undated).toBe(1);
  });
  it("widens to an entry outside the period and reads printed period dates", () => {
    const Y = ecYears({ from: "01-Jan-2017", to: "31-Dec-2018" }, entries.slice(0, 3));
    expect(Y.bars[0].year).toBe(2016);
    expect(Y.bars[Y.bars.length - 1].year).toBe(2019);
  });
  it("draws nothing for fewer than two dated documents", () => {
    expect(ecYears(ec, [entries[0], entries[4]])).toBeNull();
    expect(ecYears(ec, [])).toBeNull();
  });
  it("draws one bar a year with its count on hover, and a summary for screen readers", () => {
    const { container } = render(<EcYears ec={ec} entries={entries} />);
    const bars = container.querySelectorAll(".yr");
    expect(bars).toHaveLength(6);
    expect(bars[1].getAttribute("data-tip")).toBe("2016: 2 documents");
    expect(bars[1].style.getPropertyValue("--h")).toBe("1");
    expect(bars[3].getAttribute("data-tip")).toBe("2018: 1 document");
    expect(container.querySelector(".yrs-plot").getAttribute("aria-label")).toBe(
      "4 documents from 2015 to 2020; the most in 2016 (2).",
    );
    expect(container.textContent).toContain("1 document with no readable date is left out.");
  });
  it("sits on the EC card above the transactions", () => {
    const facts = { ec: { survey: "123", subdiv: "2", from: "2015-01-01", to: "2020-12-31", when: "2026-12-01" }, loans: { entries, loans: [] } };
    const { container } = render(<ReportPage parcel={plot()} facts={facts} now={NOW} />);
    const sec = container.querySelector('[data-sec="ec"]');
    expect(sec.querySelector("#ecYears")).toBeTruthy();
    expect(sec.textContent.indexOf("Documents registered per year")).toBeLessThan(sec.textContent.indexOf("Transaction details"));
  });
});
