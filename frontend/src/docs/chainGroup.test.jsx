import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, fireEvent, cleanup } from "@testing-library/react";

vi.mock("../report/openReport.js", () => ({ openReport: vi.fn() }));
const { useStore } = await import("../store/useStore.js");
const { groupSteps, stepDone, offeredSteps, startChain, advance, splitJointEc } = await import("./chain.js");
const { default: RunReportDialog } = await import("./RunReportDialog.jsx");
const { openReport } = await import("../report/openReport.js");

const P = (id, district = "Kancheepuram") => ({ id, survey_no: "148", subdiv: String(id), village: "Padappai", taluk: "Kundrathur", district, centroid: [12.9, 80] });

describe("groupSteps", () => {
  it("runs each ticked step for every survey that lacks it, one step kind after another; one EC per village", () => {
    const facts = { 2: { tngis: {} } };
    const steps = groupSteps([P(1), P(2)], { ec: true, tngis: true, waqf: false }, (p) => facts[p.id] || {});
    expect(steps).toEqual([
      { k: "ec", id: 1, with: [2] },
      { k: "tngis", id: 1 },
    ]);
  });
  it("surveys of another village get their own EC; a survey with its EC is left out", () => {
    const kovur = { ...P(3), village: "Kovur" };
    const facts = { 4: { ec: { survey: "148" }, loans: {} } };
    expect(groupSteps([P(1), kovur, P(2), P(4)], { ec: true }, (p) => facts[p.id] || {})).toEqual([
      { k: "ec", id: 1, with: [2] },
      { k: "ec", id: 3 },
    ]);
  });
  it("town plots get the TSLR, village plots the patta", () => {
    expect(offeredSteps(P(1, "Chennai"))).toContain("tslr");
    expect(offeredSteps(P(1))).toContain("patta");
    expect(groupSteps([P(1), P(2, "Chennai")], { tslr: true, patta: true }, () => ({}))).toEqual([
      { k: "patta", id: 1 },
      { k: "tslr", id: 2 },
    ]);
  });
  it("stepDone reads the same records as the run dialog", () => {
    expect(stepDone("gv", { tngis: { guideline: "Rs 1" } }, P(1))).toBe(true);
    expect(stepDone("tslr", { patta: {} }, P(1, "Chennai"))).toBe(true);
    expect(stepDone("waqf", {}, P(1))).toBe(false);
  });
});

describe("a run over a group", () => {
  beforeEach(() => {
    cleanup();
    localStorage.clear();
    vi.mocked(openReport).mockClear();
    useStore.setState({ parcel: P(1), group: [P(1), P(2)], facts: {}, dialog: null, chain: null });
  });

  it("shows each survey before its step, and opens the report at the end", () => {
    startChain([
      { k: "waqf", id: 2 },
      { k: "waqf", id: 1 },
    ]);
    expect(useStore.getState().parcel.id).toBe(2);
    expect(useStore.getState().dialog.kind).toBe("waqf");
    advance();
    expect(useStore.getState().parcel.id).toBe(1);
    advance();
    expect(useStore.getState().chain).toBeNull();
    expect(openReport).toHaveBeenCalledWith({ force: true });
  });

  it("the what-to-fetch dialog names the surveys, counts what each has, and starts a run per survey", () => {
    useStore.setState({ facts: { 1: { waqf: { status: "clear" } } } });
    render(<RunReportDialog />);
    expect(document.querySelector("#runSurveys").textContent).toContain("2 surveys in one report: S.No. 148/1, S.No. 148/2");
    expect(document.querySelector(".runpick[data-k='waqf']").closest("label").textContent).toContain("Fetched for 1 of 2 surveys");
    fireEvent.click(document.querySelector("#runGo"));
    const steps = useStore.getState().chain.steps;
    expect(steps.filter((s) => s.k === "waqf")).toEqual([{ k: "waqf", id: 2 }]);
    expect(steps.filter((s) => s.k === "ec")).toEqual([{ k: "ec", id: 1, with: [2] }]);
  });

  it("a joint EC step opens the EC dialog with the other surveys; too many entries splits it into one EC each", () => {
    startChain([{ k: "ec", id: 1, with: [2] }, { k: "waqf", id: 1 }]);
    expect(useStore.getState().dialog).toMatchObject({ kind: "ec", props: { forReport: true, joint: [2] } });
    splitJointEc();
    expect(useStore.getState().chain.steps).toEqual([{ k: "ec", id: 1 }, { k: "ec", id: 2 }, { k: "waqf", id: 1 }]);
    expect(useStore.getState().dialog.props.joint).toBeUndefined();
    expect(useStore.getState().parcel.id).toBe(1);
  });

  it("opens TNGIS A-Register (instead of eservices OTP) for the areg step", () => {
    startChain(["areg"]);
    expect(useStore.getState().dialog).toMatchObject({
      kind: "tngis",
      props: { forReport: true, recordKind: "areg" },
    });
  });
});
