// Report polish 2: draft deed schedule, HT line clearances, no recorded access, loan release dates, next-step
// priorities, and the parent-survey and combined title chains.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { clearance, clearanceText } from "./logic/htClearance.js";
import { prioritised, stepPriority } from "./logic/stepPriority.js";
import { noRecordedAccess } from "./logic/access.js";
import { NO_SURVEY, deedSchedule, pattaNumber, recital } from "./logic/deedSchedule.js";
import { combinedChain, parentDocs } from "./logic/titleChain.js";
import { resolveChecks } from "./logic/checks.js";
import { RULES } from "./logic/checkDefs.js";
import { ruleText } from "./logic/ruleText.js";
import { reportModel } from "./logic/reportModel.js";
import { TitleTimeline, CombinedTimeline } from "./bodies/TitleTimeline.jsx";
import { ownership } from "./logic/ownership.js";
import { NextSteps } from "./page/NextSteps.jsx";
import { PowerCard } from "./page/cards/PowerCard.jsx";
import { ShapeBody } from "./bodies/ShapeBody.jsx";
import { EcBody } from "./page/cards/EcBody.jsx";
import { plot, powerCross, powerCorr, ecOpen, loansOpen } from "./logic/testFixtures.js";

afterEach(cleanup);
const NOW = new Date("2026-12-16T10:00:00Z");

const sale = (doc_no, date, executant, claimant, surveys) => ({ doc_no, date, nature: "Sale deed", kind: "sale", executant, claimant, surveys });

describe("HT line clearance (CEA 2023, regulation 63)", () => {
  it("follows the regulation by voltage", () => {
    expect(clearance(0)).toBeNull();
    expect(clearance(11)).toEqual({ horizontal_m: 1.2, vertical_m: 3.7 });
    expect(clearance(22)).toEqual({ horizontal_m: 2.0, vertical_m: 3.7 });
    expect(clearance(33)).toEqual({ horizontal_m: 2.0, vertical_m: 3.7 });
    expect(clearance(66)).toEqual({ horizontal_m: 2.3, vertical_m: 4.0 });
    expect(clearance(110)).toEqual({ horizontal_m: 2.9, vertical_m: 4.6 }); // their sample's 2.9 m
    expect(clearance(230)).toEqual({ horizontal_m: 3.8, vertical_m: 5.5 });
    expect(clearance(400)).toEqual({ horizontal_m: 5.6, vertical_m: 7.3 });
    expect(clearanceText(110)).toBe("at least 2.9 m sideways from the nearest wire of the 110 kV line");
  });
  it("puts the clearance in the finding's action and cites the 2023 regulation", () => {
    const c = (power) => resolveChecks(plot({ power }), {}, NOW).find((x) => x.id === "ht_line");
    expect(c(powerCross).action).toMatch(/^No building may go under the line\. Any building must stay at least 2\.9 m sideways/);
    expect(c(powerCorr).action).toMatch(/^Any building must stay at least 2 m sideways from the nearest wire of the 33 kV line/);
    expect(RULES.htLine).toMatch(/Regulations, 2023, regulation 63/);
  });
  it("shows the clearance for each voltage in the power card", () => {
    const P = { ...powerCross, near: [{ kv: 33, kind: "line", distance_m: 120 }] };
    const ht = (pp) => resolveChecks(pp, {}, NOW).find((x) => x.id === "ht_line");
    const pp = plot({ power: P });
    const { container } = render(<PowerCard p={pp} c={ht(pp)} />);
    expect(container.querySelector("#htClearance").textContent).toContain(
      "110 kV: 2.9 m sideways from the nearest wire; 4.6 m above any part of a building it passes over",
    );
    expect(container.querySelector("#htClearance").textContent).toContain("33 kV: 2 m sideways");
    cleanup();
    const clear = plot({ power: { status: "clear", crosses: [], corridor: [], near: [] } });
    expect(render(<PowerCard p={clear} c={ht(clear)} />).container.querySelector("#htClearance")).toBeNull();
  });
});

describe("no recorded access", () => {
  const shape = (open_sides) => ({ status: "ok", label: "Rectangle", aspect: 1.5, tilt_deg: 2, corners: 4, open_sides, likely_front: null,
    sides: ["N", "E", "S", "W"].map((faces) => ({ faces, length_m: 30, open_m: 0, bearing: 0 })) });
  it("is told only when every side adjoins a survey", () => {
    expect(noRecordedAccess(plot({ shape: shape([]) }))).toBe(true);
    expect(noRecordedAccess(plot({ shape: shape(["N"]) }))).toBe(false);
    expect(noRecordedAccess(plot({ shape: { ...shape([]), open_sides: undefined } }))).toBeNull();
    expect(noRecordedAccess(plot())).toBeNull();
  });
  it("warns on the shape card, to confirm and in the next steps", () => {
    const p = plot({ shape: shape([]) });
    expect(render(<ShapeBody p={p} />).container.querySelector("#noAccess").textContent).toContain("No recorded access.");
    const t = ruleText(p, {}, reportModel(p, {}, NOW).sc);
    expect(t.to_confirm.map((x) => x.title)).toContain("No recorded access to the plot");
    expect(t.next_steps.some((x) => /right of way/.test(x))).toBe(true);
    cleanup();
    expect(render(<ShapeBody p={plot({ shape: shape(["E"]) })} />).container.querySelector("#noAccess")).toBeNull();
  });
});

describe("loans: created and released", () => {
  it("shows each loan's document and date, and the release with its date", () => {
    const L = {
      ...loansOpen,
      entries: [...loansOpen.entries, { doc_no: "160/2003", date: "14/08/2003", nature: "Receipt", kind: "loan closed" }],
    };
    const { container } = render(<EcBody p={plot()} ec={ecOpen} L={L} />);
    const rows = [...container.querySelectorAll("table")[0].querySelectorAll("tr")].map((r) => r.textContent);
    expect(rows[0]).toBe("LenderAmountTypeCreatedReleased");
    expect(rows[1]).toBe("State Bank₹500,000MortgageDoc 200/200511/05/2005Open: no release found");
    expect(rows[3]).toBe("LIC–MortgageDoc 150/2000Released · Doc 160/200314/08/2003");
  });
});

describe("next-step priorities", () => {
  it("tags steps from their wording and puts high ones first", () => {
    expect(stepPriority("Ask the seller for the loan closure letter and the registered receipt")).toBe("high");
    expect(stepPriority("Just before registration, get a fresh EC up to the month of registration")).toBe("medium");
    expect(stepPriority("Visit the plot at different times of day")).toBe("");
    const steps = ["Get the FMB sketch and compare it.", "Visit the plot.", "Search eCourts for court cases naming the owners."];
    expect(prioritised(steps).map((x) => x.priority)).toEqual(["high", "medium", ""]);
    const { container } = render(<NextSteps steps={steps} />);
    const li = [...container.querySelectorAll("#rSteps li")].map((x) => x.textContent);
    expect(li).toEqual([
      "High · before any advance Search eCourts for court cases naming the owners.",
      "Medium · before registration Get the FMB sketch and compare it.",
      "Visit the plot.",
    ]);
  });
});

describe("title chain views", () => {
  const f = {
    ec: { survey: "148", subdiv: "1", sro: "Padappai" },
    loans: {
      entries: [
        sale("10/1985", "02/04/1985", "Muthu", "Kannan", ["148"]),
        sale("100/1999", "10/03/1999", "Kannan", "Ravi", ["148/1"]),
        sale("200/2005", "15/06/2005", "Ravi", "Rajesh Kumar S", ["148/1"]),
      ],
    },
  };
  it("puts deeds naming only the parent survey under their own heading", () => {
    expect([...parentDocs(f)]).toEqual(["10/1985"]);
    const { container } = render(<TitleTimeline f={f} o={ownership(f)} />);
    expect([...container.querySelectorAll(".tl-grp")].map((x) => x.textContent)).toEqual([
      "Deeds that name only the parent survey (148)",
      "Deeds that name S.No. 148/1",
    ]);
    expect(container.textContent).toContain("held about 14 years");
  });
  it("joins every survey's transfers in one timeline, a shared deed once", () => {
    const g = { ec: { survey: "148", subdiv: "2" }, loans: { entries: [sale("10/1985", "02/04/1985", "Muthu", "Kannan", ["148"]), sale("150/2001", "01/01/2001", "Kannan", "Selvi", ["148/2"])] } };
    const members = [{ label: "148/1", f }, { label: "148/2", f: g }];
    const all = combinedChain(members);
    expect(all.map((e) => `${e.doc_no}:${e.labels.join("+")}`)).toEqual(["10/1985:148/1+148/2", "100/1999:148/1", "150/2001:148/2", "200/2005:148/1"]);
    const { container } = render(<CombinedTimeline members={members} />);
    expect(container.querySelector("#blockChain h4").textContent).toBe("All transfers across the 2 surveys, by date");
    expect(container.querySelectorAll(".tsv")[0].textContent).toBe("S.No. 148/1, 148/2");
  });
});

describe("draft deed schedule", () => {
  const p = plot({
    survey_no: "148", subdiv: "1", village: "Padappai", taluk: "Kundrathur", district: "Kancheepuram",
    boundaries: { north: ["147"], east: ["149", "150"], south: [], west: ["146/2"] },
  });
  const f = {
    patta: { fields: { "Patta No": "1234", "Owner(s)": "Rajesh Kumar S" }, rows: [["148", "1", "0 - 12.00", "Punjai"]] },
    ec: { survey: "148", subdiv: "1", sro: "Padappai", reg_district: "Chengalpattu" },
    loans: { entries: [sale("100/1999", "10/03/1999", "Kannan", "Ravi", ["148/1"]), { ...sale("200/2005", "15/06/2005", "Ravi", "Rajesh Kumar S"), extent: "0.12.00 Hect" }] },
  };
  it("drafts the schedule, boundaries and recitals from the patta, map and EC", () => {
    const d = deedSchedule(p, f);
    expect(d.schedule).toBe(
      "All that piece of land in Padappai village, Kundrathur taluk, Kancheepuram district within the Padappai Sub-Registrar Office (Chengalpattu registration district), comprised in S.No. 148/1, patta number 1234, measuring 0 - 12.00 (hectare - are), that is 1,200 m² or about 12,917 sq ft.",
    );
    expect(d.boundaries).toEqual([["North", "S.No. 147"], ["East", "S.No. 149, S.No. 150"], ["South", NO_SURVEY], ["West", "S.No. 146/2"]]);
    expect(d.recitals).toEqual([
      "Kannan transferred the land to Ravi by a sale deed, document 100/1999 dated 10/03/1999, registered at Padappai SRO.",
      "Ravi transferred the land to Rajesh Kumar S by a sale deed, document 200/2005 dated 15/06/2005, registered at Padappai SRO (extent 0.12.00 Hect).",
    ]);
    expect(d.gaps).toEqual([]);
  });
  it("says what to fill in when a record is missing", () => {
    const d = deedSchedule({ ...p, boundaries: undefined }, {});
    expect(d.schedule).toMatch(/measuring \[extent as per the patta\]\.$/);
    expect(d.boundaries).toBeNull();
    expect(d.gaps).toEqual([
      "The patta has not been read: take the extent and patta number from it.",
      "The plot is not on the map: take the boundaries from the FMB sketch and the parent deed.",
      "The EC has not been fetched: the title recitals need it.",
    ]);
    expect(pattaNumber({ fields: { "பட்டா எண்": "77" } })).toBe("77");
    expect(recital({ doc_no: "1/2000", nature: "Agreement" })).toBe("The owner named in the EC transferred the land to the buyer named in the EC by an agreement deed, document 1/2000.");
  });
  it("is a section of the report", () => {
    const { container } = render(<ReportPage parcel={p} facts={f} now={NOW} />);
    const t = container.querySelector('[data-sec="deed"]').textContent;
    expect(t).toContain("Draft deed schedule");
    expect(t).toContain("patta number 1234");
    expect(t).toContain("not legal wording");
  });
});
