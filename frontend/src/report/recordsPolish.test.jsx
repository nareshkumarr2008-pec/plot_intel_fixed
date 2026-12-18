// Records polish: the patta extent in buyers' units, the land type in plain words, the extent and years held in the
// title chain, the earliest owner, and the patta extent in the multi-survey summary.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { extentM2, extentUnits, landTypeWords, mapVsPatta, pattaExtent } from "./logic/pattaExtent.js";
import { heldFor, ownerSince, titleChain } from "./logic/titleChain.js";
import { TitleTimeline } from "./bodies/TitleTimeline.jsx";
import { ownership } from "./logic/ownership.js";
import { plot } from "./logic/testFixtures.js";

afterEach(cleanup);

const NOW = new Date("2026-12-16T10:00:00Z");

describe("extent", () => {
  it("reads hectare - are and hectare.are.m² and nothing else", () => {
    expect(extentM2("0 - 24.00")).toBe(2400);
    expect(extentM2("0 - 38.50")).toBe(3850);
    expect(extentM2("0.45.50 Hect")).toBe(4550);
    expect(extentM2("1-02")).toBe(10200);
    expect(extentM2("1.50")).toBeNull();                 // a tax (theervai) cell, rupees and paise
    expect(extentM2("Punjai")).toBeNull();
  });
  it("gives the units buyers use", () => {
    expect(extentUnits(2400)).toBe("2,400 m² · 25,833 sq ft · 0.59 acre · 59.3 cents");
  });
  it("takes only the rows of this survey and sub-division from the patta", () => {
    const patta = {
      rows: [
        ["Survey no", "Sub-division", "Extent (Hect - Are)", "Land type"],
        ["148", "1", "0 - 12.00", "Punjai"],
        ["148", "2", "0 - 08.00", "Punjai"],
        ["146/2", "0.04.00", "1.50"],
      ],
    };
    expect(pattaExtent(patta, { survey_no: "148", subdiv: "1" })).toEqual({ m2: 1200, text: "0 - 12.00", rows: 1, kist: null });
    expect(pattaExtent(patta, { survey_no: "146", subdiv: "2" })).toEqual({ m2: 400, text: "0.04.00", rows: 1, kist: 1.5 });
    expect(pattaExtent(patta, { survey_no: "148", subdiv: "" }).m2).toBe(2000);         // the whole survey
    expect(pattaExtent(patta, { survey_no: "99", subdiv: "" })).toBeNull();
    expect(pattaExtent({ rows: [] }, { survey_no: "148" })).toBeNull();
  });
  it("notes a map outline far from the patta extent", () => {
    expect(mapVsPatta({ geometry: {}, area_sqm: 3144 }, 2400)).toBe(
      "The map outline is 31% larger than the patta extent; the patta and the FMB sketch are the record.",
    );
    expect(mapVsPatta({ geometry: {}, area_sqm: 2500 }, 2400)).toBe("");
    expect(mapVsPatta({ area_sqm: 9000 }, 2400)).toBe("");                   // no map outline
  });
  it("names the land type in plain words", () => {
    expect(landTypeWords("Punjai")).toBe("dry land");
    expect(landTypeWords("நன்செய்")).toMatch(/^wet \(irrigated\) land/);
    expect(landTypeWords("Manavari")).toBe("rain-fed dry land");
    expect(landTypeWords("Something else")).toBe("");
  });
});

describe("title chain", () => {
  const f = {
    ec: { survey: "148/1" },
    loans: {
      entries: [
        { doc_no: "100/1999", date: "10/03/1999", nature: "Sale", kind: "sale", executant: "Kannan", claimant: "Ravi", extent: "0.12.00 Hect" },
        { doc_no: "200/2005", date: "15/06/2005", nature: "Sale", kind: "sale", executant: "Ravi", claimant: "Rajesh Kumar S" },
      ],
    },
  };
  it("gives the years each owner held the land and the latest owner's start", () => {
    const [{ events }] = titleChain(f);
    expect(heldFor(events[0], events[1])).toBe("held about 6 years");
    expect(heldFor(events[1], { t: null })).toBe("");
    expect(ownerSince(events[1])).toBe("owner since 2005");
  });
  it("shows the earliest owner, the extent and the years held", () => {
    const { container } = render(<TitleTimeline f={f} o={ownership(f)} />);
    const t = container.textContent;
    expect(t).toContain("Earliest owner on record: Kannan, before 10/03/1999");
    expect(t).toContain("extent 0.12.00 Hect · held about 6 years");
    expect(t).toContain("owner since 2005");
  });
});

describe("patta card", () => {
  it("shows the extent of this survey and the land type in plain words", () => {
    const patta = {
      fields: { "Owner(s)": "Rajesh Kumar S", "Land type": "Punjai" },
      surveys: ["123/2"],
      rows: [["123", "2", "0 - 12.00", "Punjai"]],
      source: "eservices",
      when: "2026-12-01",
    };
    const { container } = render(<ReportPage parcel={plot()} facts={{ patta }} now={NOW} />);
    const t = container.querySelector('[data-sec="patta"]').textContent;
    expect(t).toContain("0 - 12.00 (hectare - are) = 1,200 m² · 12,917 sq ft · 0.30 acre · 29.7 cents");
    expect(t).toContain("Land type, in plain wordsdry land");
  });
});
