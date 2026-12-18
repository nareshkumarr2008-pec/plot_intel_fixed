import { describe, it, expect } from "vitest";
import { verdictLine, reasonText, missingRecords, progress, LINE_STATUS } from "./verdictLine.js";
import { buildModel } from "./reportModel.js";
import { VERDICTS } from "./verdict.js";
import { CLEAR, CONFIRM, ADVERSE, NOT_CHECKED } from "./checkStatus.js";
import { ecOpen, loansOpen, loansNil, rwClear } from "./testFixtures.js";

const NOW = new Date("2026-12-18T10:00:00Z");
const plot = {
  id: 1,
  survey_no: "148",
  subdiv: "",
  village: "Kelambakkam",
  taluk: "Tiruporur",
  district: "Chengalpattu",
  lgd: 629418,
  area_sqm: 2226,
  centroid: [12.78, 80.22],
  geometry: { type: "Polygon", coordinates: [[[80.22, 12.78], [80.221, 12.78], [80.221, 12.781], [80.22, 12.78]]] },
  road_widening: rwClear,
};
const patta = (owner) => ({ source: "tngis", when: "2026-12-01T00:00:00Z", fields: { "Owner(s)": owner, "Land type": "Punjai" }, surveys: ["148"], rows: [] });
const ec = { ...ecOpen, survey: "148", subdiv: "", from: "1990-01-01", to: "2026-10-31", when: "2026-12-01T00:00:00Z" };
const lineFor = (facts) => {
  const m = buildModel(plot, facts, NOW);
  return verdictLine(m.sc.verdict, m.checks);
};

describe("verdictLine", () => {
  it("is grey and asks for the missing records when nothing is fetched", () => {
    const l = lineFor({});
    expect(l.id).toBe("inconclusive");
    expect(l.status).toBe(NOT_CHECKED);
    expect(l.text).toBe("Get 2 more records to finish the check.");
  });

  it("counts things to check when the EC shows open loans", () => {
    const l = lineFor({ ec, loans: loansOpen, patta: patta("Anitha Murugan") });
    expect(l.id).toBe("resolve");
    expect(l.status).toBe(CONFIRM);
    expect(l.text).toMatch(/^\d+ things? to check before you pay an advance\.$/);
  });

  it("never says safe", () => {
    for (const facts of [{}, { ec, loans: loansNil, patta: patta("Anitha Murugan") }, { ec, loans: loansOpen }])
      expect(lineFor(facts).text.toLowerCase()).not.toContain("safe");
  });

  it.each([
    [{ ...VERDICTS.stop, reasons: ["Listed as Waqf land"] }, "Stop: listed as Waqf land."],
    [{ ...VERDICTS.stop, reasons: ["EC names a pending case."] }, "Stop: EC names a pending case."],
    [{ ...VERDICTS.resolve, reasons: ["a"] }, "1 thing to check before you pay an advance."],
    [{ ...VERDICTS.resolve, reasons: ["a", "b", "c"] }, "3 things to check before you pay an advance."],
  ])("words %j as %s", (v, text) => {
    expect(verdictLine(v, []).text).toBe(text);
  });

  it("counts the records a clear verdict rests on", () => {
    const checks = [
      { id: "encumbrance", record: "ec", status: CLEAR, checkedAt: "x" },
      { id: "ec_coverage", record: "ec", status: CLEAR, checkedAt: "x" },
      { id: "patta", record: "patta", status: CLEAR, checkedAt: "y" },
      { id: "water", record: "map", status: NOT_CHECKED },
    ];
    expect(verdictLine(VERDICTS.clear, checks)).toEqual({
      id: "clear",
      status: CLEAR,
      text: "No problems found in the 2 records we checked.",
    });
  });

  it("uses the singular for one missing record", () => {
    const checks = [
      { id: "encumbrance", record: "ec", key: true, status: NOT_CHECKED },
      { id: "ec_coverage", record: "ec", key: true, status: NOT_CHECKED },
    ];
    expect(verdictLine(VERDICTS.inconclusive, checks).text).toBe("Get 1 more record to finish the check.");
  });

  it("treats an unknown verdict as grey", () => {
    expect(verdictLine(null, []).status).toBe(NOT_CHECKED);
  });

  it("maps every verdict to a status", () => {
    expect(Object.keys(LINE_STATUS).sort()).toEqual(Object.keys(VERDICTS).sort());
    expect(LINE_STATUS.stop).toBe(ADVERSE);
  });
});

describe("helpers", () => {
  it("reasonText lowercases a sentence start but keeps acronyms", () => {
    expect(reasonText("Listed as Waqf land.")).toBe("listed as Waqf land");
    expect(reasonText("EC covers 12 years")).toBe("EC covers 12 years");
    expect(reasonText("")).toBe("");
  });

  it("missingRecords lists each record once", () => {
    const checks = [
      { key: true, record: "ec", status: NOT_CHECKED },
      { key: true, record: "ec", status: CONFIRM },
      { key: true, record: "patta", status: CLEAR },
      { key: false, record: "waqf", status: NOT_CHECKED },
    ];
    expect(missingRecords(checks)).toEqual(["ec"]);
  });

  it("progress counts done checks", () => {
    expect(progress([{ status: CLEAR }, { status: NOT_CHECKED }, { status: ADVERSE }]).text).toBe("2 of 3 checks done");
  });
});
