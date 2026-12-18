import { describe, it, expect, beforeEach } from "vitest";
import { render, fireEvent, cleanup, act } from "@testing-library/react";
import { useStore } from "../store/useStore.js";
import GroupBox, { groupWarnings } from "./GroupBox.jsx";

const sq = (x0) => ({ type: "Polygon", coordinates: [[[x0, 12.9], [x0 + 0.001, 12.9], [x0 + 0.001, 12.901], [x0, 12.901], [x0, 12.9]]] });
const P = (id, x0, village = "Padappai") => ({ id, survey_no: "148", subdiv: String(id), village, area_sqm: 1000, centroid: [12.9, x0], geometry: sq(x0) });
const $ = (s) => document.querySelector(s);

describe("<GroupBox>", () => {
  beforeEach(() => {
    cleanup();
    useStore.setState({ parcel: P(1, 80), pin: null, group: [], adding: false, facts: {} });
  });

  it("offers to add a survey, then lists the group with the hint while adding", () => {
    render(<GroupBox />);
    fireEvent.click($("#grpAdd"));
    expect($("#grpHint").textContent).toContain("Click the adjoining plots");
    act(() => useStore.getState().toggleInGroup(P(2, 80.001), 0, 0));
    expect([...document.querySelectorAll(".grp-s")].map((b) => b.textContent)).toEqual(["S.No. 148/1Padappai", "S.No. 148/2Padappai"]);
    expect($("#grpBox").textContent).toContain("21,528 sq ft in all on the map");
    fireEvent.click($("#grpDone"));
    expect(useStore.getState().adding).toBe(false);
    expect($("#grpMore")).toBeTruthy();
  });

  it("a listed survey is shown in the panel, and × takes it out", () => {
    useStore.setState({ group: [P(1, 80), P(2, 80.001)], parcel: P(1, 80) });
    render(<GroupBox />);
    fireEvent.click(document.querySelector('.grp-s[data-id="2"]'));
    expect(useStore.getState().parcel.id).toBe(2);
    fireEvent.click(document.querySelector('[aria-label="Take S.No. 148/1 out of the report"]'));
    expect(useStore.getState().group.map((q) => q.id)).toEqual([2]);
  });

  it("report on this survey only leaves the group", () => {
    useStore.setState({ group: [P(1, 80), P(2, 80.001)] });
    render(<GroupBox />);
    fireEvent.click($("#grpLeave"));
    expect(useStore.getState().group).toEqual([]);
    expect($("#grpAdd")).toBeTruthy();
  });
});

describe("groupWarnings", () => {
  it("names a survey that touches no other, and several villages", () => {
    expect(groupWarnings([P(1, 80), P(2, 80.001)])).toEqual([]);
    expect(groupWarnings([P(1, 80), P(3, 80.01, "Kovur")])).toEqual([
      "S.No. 148/3 does not touch the other surveys.",
      "The surveys are in 2 villages: Padappai, Kovur.",
    ]);
  });
});
