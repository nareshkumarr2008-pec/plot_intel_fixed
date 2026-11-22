// Extra pure helpers (derived from legacy open()).
import * as L from "../logic.js";
import { plot, docPlot, rwClear, waterInside, ecOpen, loansOpen, patta, fmb } from "./testFixtures.js";

describe("extra pure helpers (derived from legacy open())", () => {
  it("verdictClass", () => {
    expect(L.verdictClass("HIGH")).toBe("bad");
    expect(L.verdictClass("MEDIUM")).toBe("warn");
    expect(L.verdictClass("LOW")).toBe("good");
  });
  it("reportId", () => {
    const now = new Date("2026-03-05T10:00:00Z");
    expect(L.reportId(plot(), now)).toBe("LV-20260305-987");
    expect(L.reportId(docPlot, now)).toBe("LV-20260305-DOC" + String(now.getTime()).slice(-5));
  });
  it("barFill", () => {
    expect(L.barFill({ pts: 0, max: 30 })).toEqual({ pct: "0", cls: "z" });
    expect(L.barFill({ pts: 25, max: 30 })).toEqual({ pct: "83", cls: "h" });
    expect(L.barFill({ pts: 5, max: 30 })).toEqual({ pct: "17", cls: "" });
  });
  it("ecSurveyMismatch / pattaSurveyMismatch", () => {
    expect(L.ecSurveyMismatch({ survey: "123/2, 124" }, plot())).toBe(false);
    expect(L.ecSurveyMismatch({ survey: "99" }, plot())).toBe(true);
    expect(L.pattaSurveyMismatch({ surveys: ["99/1"] }, plot())).toBe(true);
    expect(L.pattaSurveyMismatch({ surveys: ["123/4"] }, plot())).toBe(false);
    expect(L.pattaSurveyMismatch({}, plot())).toBe(false);
  });
  it("checklists structure", () => {
    const { clear, open } = L.checklists(plot({ road_widening: rwClear, water: waterInside }), { ec: ecOpen, loans: loansOpen, patta, fmb });
    expect(clear.map((x) => x[0])).toContain("No NH widening corridor on this survey");
    expect(open.map((x) => x[0])).toContain("2 loan(s) with no release in the EC");
    expect(open[open.length - 1][0]).toBe("Court cases, land use and approvals not checked by this tool");
    expect(open.map((x) => x[0])).toContain("Plot overlaps a water body");
    const doc = L.checklists(docPlot, {});
    expect(doc.open.map((x) => x[0])).toContain("Encumbrance certificate not fetched");
    expect(doc.open.map((x) => x[0])).toContain("Plot not on the map: boundary, area and road widening not checked");
  });
  it("mergeSummary / summaryErrorMessage", () => {
    const t = { headline: "H", summary: "S", to_confirm: [{ title: "a" }], next_steps: ["n"] };
    const m = L.mergeSummary(t, { summary: "AI S", next_steps: [], written_by: "Claude" });
    expect(m.headline).toBe("H");
    expect(m.summary).toBe("AI S");
    expect(m.to_confirm).toBe(t.to_confirm);
    expect(m.next_steps).toBe(t.next_steps);
    expect(m.statusText).toBe("Summary written by Claude");
    expect(m.footer).toContain("written by Claude from the facts");
    expect(L.summaryErrorMessage(500, { detail: "boom" })).toBe("boom");
    expect(L.summaryErrorMessage(502, { detail: [{}] })).toBe("HTTP 502");
    expect(L.summaryErrorMessage(500, {})).toBe("HTTP 500");
  });
});

import { score as score2 } from "./score.js";
import { contradictsLevel } from "./aiConsistency.js";

describe("score: completeness, hard stops, AI consistency", () => {
  const plot = { road_widening: { status: "clear" } };
  it("reports incomplete when checks are missing", () => {
    const s = score2(plot, {});
    expect(s.incomplete).toBe(true);
    expect(s.checksDone).toBe(1);
    expect(s.checksTotal).toBe(5);
  });
  it("Waqf listing forces HIGH even when points are low", () => {
    const s = score2(plot, { waqf: { status: "waqf" }, patta: { rows: [] }, fmb: {} });
    expect(s.baseLevel).not.toBe("HIGH");
    expect(s.level).toBe("HIGH");
    expect(s.hardStops.length).toBeGreaterThan(0);
  });
  it("notified acquisition forces HIGH", () => {
    expect(score2({ road_widening: { status: "notified" } }, {}).level).toBe("HIGH");
  });
  it("flags AI text that contradicts the level", () => {
    expect(contradictsLevel("HIGH", "Low risk, all clear")).toBe(true);
    expect(contradictsLevel("LOW", "High risk, avoid")).toBe(true);
    expect(contradictsLevel("HIGH", "Open loans need checking")).toBe(false);
  });
});
