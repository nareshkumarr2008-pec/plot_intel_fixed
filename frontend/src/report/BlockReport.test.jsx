import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, act, waitFor, cleanup, fireEvent } from "@testing-library/react";
import { useStore } from "../store/useStore.js";
import ReportPage from "./ReportPage.jsx";
import LandReportHost from "./LandReport.jsx";

const sq = (x0) => ({ type: "Polygon", coordinates: [[[x0, 12.9], [x0 + 0.001, 12.9], [x0 + 0.001, 12.901], [x0, 12.901], [x0, 12.9]]] });
const P = (id, x0, extra = {}) => ({
  id,
  survey_no: "148",
  subdiv: String(id),
  village: "Padappai",
  taluk: "Kundrathur",
  district: "Kancheepuram",
  lgd: 1,
  area_sqm: 1000,
  centroid: [12.9005, x0 + 0.0005],
  geometry: sq(x0),
  road_widening: { status: "clear", sources_checked: ["NH centre lines"] },
  ...extra,
});
const patta = (owner, pdf) => ({ source: "tngis", when: "2026-12-01T00:00:00Z", pdf_url: pdf, fields: { "Owner(s)": owner, "Land type": "Punjai" }, rows: [] });
const group = () => [
  { parcel: P(1, 80), facts: { patta: patta("Rajesh Kumar S", "/files/p1.pdf") } },
  {
    parcel: P(2, 80.001, { road_widening: { status: "notified", notices: [{ road: "SH-48", width_m: 30 }] } }),
    facts: { patta: patta("Venkatesan R", "/files/p2.pdf") },
  },
];
const NOW = new Date("2026-12-16T10:00:00Z");
const summaryCalls = () => fetch.mock.calls.filter((c) => String(c[0]).includes("/report/summary"));

beforeEach(() => {
  globalThis.fetch = vi.fn(() => new Promise(() => {}));
});
afterEach(() => {
  cleanup();
  useStore.getState().setReport(null);
  document.body.className = "";
});

describe("report on several surveys", () => {
  it("block summary, block checks, a section per survey and the site checks once", () => {
    const { container } = render(<ReportPage group={group()} now={NOW} />);
    const $ = (s) => container.querySelector(s);
    expect($("h1").textContent).toBe("Surveys 148/1 and 148/2, Padappai.");
    expect($("#landReport").className).toBe("block");
    const rows = [...container.querySelectorAll("#blockSummary tr")].map((r) => r.textContent);
    expect(rows[1]).toContain("S.No. 148/1Rajesh Kumar SPunjai–10,764 sq ft");
    expect(rows[3]).toContain("21,528 sq ft");
    expect($("#blockSummary").textContent).toContain("2 different owners");
    expect($("#sv-0 h2").textContent).toBe("S.No. 148/1, records");
    expect($("#sv-1 h2").textContent).toBe("S.No. 148/2, records");
    expect(container.querySelectorAll('[data-sec="patta"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-sec="road"]')).toHaveLength(1);
    const by = $('[data-sec="road"] .bysv').textContent;
    expect(by).toContain("S.No. 148/1");
    expect(by).toContain("S.No. 148/2");
    expect(container.textContent).toContain("each score part takes the survey with the most points");
    expect([...container.querySelectorAll("#rSteps li")].length).toBeGreaterThan(0);
  });

  it("a joint EC is shown once, and the other survey points to it", () => {
    const ec = (sub) => ({ survey: "148", subdiv: sub, from: "2000-01-01", to: "2026-10-31", sro: "Padappai", nil: true, joint: ["148/1", "148/2"], joint_id: "S1" });
    const loans = { open_loans: 0, loans: [], entries: [], verdict: "No documents", method: "nil EC" };
    const g = group();
    g[0].facts = { ...g[0].facts, ec: ec("1"), loans };
    g[1].facts = { ...g[1].facts, ec: ec("2"), loans };
    const { container } = render(<ReportPage group={g} now={NOW} />);
    expect(container.querySelectorAll('[data-sec="ec"]')).toHaveLength(1);
    const notes = [...container.querySelectorAll(".ecjoint")].map((n) => n.textContent);
    expect(notes).toEqual([
      "One EC covers S.No. 148/1 and 148/2.",
      "The EC of S.No. 148/2 was searched together with S.No. 148/1 in one EC; see S.No. 148/1.",
    ]);
    expect(container.querySelector('.ecjoint a[href="#sv-0"]')).toBeTruthy();
  });

  it("a one-survey report has no block parts", () => {
    const { container } = render(<ReportPage parcel={P(1, 80)} facts={{}} now={NOW} />);
    expect(container.querySelector("#blockSummary")).toBeNull();
    expect(container.querySelector(".bysv")).toBeNull();
    expect(container.querySelector("h1").textContent).toBe("Survey 148/1, Padappai.");
  });

  it("the modal titles the block, sends one name-free summary request and lists each survey's PDFs", async () => {
    render(<LandReportHost />);
    const g = group();
    act(() => useStore.getState().setReport({ parcel: g[0].parcel, facts: g[0].facts, group: g }));
    expect(document.querySelector("#rmTitle").textContent).toBe("Surveys 148/1 and 148/2, Padappai");
    expect(summaryCalls()).toHaveLength(1);
    const body = summaryCalls()[0][1].body;
    expect(JSON.parse(body).facts.block.surveys).toEqual(["148/1", "148/2"]);
    expect(body).not.toMatch(/Rajesh|Venkatesan/);
    const frame = document.querySelector("#rmFrame");
    await waitFor(() => expect(frame.contentDocument.querySelector("#blockSummary")).toBeTruthy());
    fireEvent.click(document.querySelector("#rmSep"));
    const links = [...document.querySelectorAll("a[download]")].map((a) => [a.textContent, a.getAttribute("download")]);
    expect(links).toEqual(
      expect.arrayContaining([
        [expect.stringContaining("S.No. 148/1: Patta"), "Patta-Chitta_survey-148-1_Padappai.pdf"],
        [expect.stringContaining("S.No. 148/2: Patta"), "Patta-Chitta_survey-148-2_Padappai.pdf"],
      ]),
    );
  });
});
