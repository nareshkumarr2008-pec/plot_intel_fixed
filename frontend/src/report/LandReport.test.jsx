import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act, waitFor, cleanup, fireEvent } from "@testing-library/react";
import { useStore } from "../store/useStore.js";
import ReportPage, { reportTitle } from "./ReportPage.jsx";
import LandReportHost, { snapshot } from "./LandReport.jsx";
import { reportId } from "./logic.js";

const sq = [
  [
    [80, 10],
    [80.001, 10],
    [80.001, 10.001],
    [80, 10.001],
    [80, 10],
  ],
];
const onMap = () => ({
  id: 4242,
  survey_no: "12",
  subdiv: "3",
  village: "Kovur",
  taluk: "Poonamallee",
  district: "Chengalpattu",
  lgd: 1234,
  area_sqm: 1000,
  centroid: [80.0005, 10.0005],
  neighbours: ["13", "14"],
  geometry: { type: "Polygon", coordinates: sq },
  road_widening: { status: "clear", sources_checked: ["NH centre lines"], nearest_nh: { road: "NH48", distance_m: 3200 } },
});
const offMap = () => ({ id: null, survey_no: "7", village: "Mylapore", taluk: "Mambalam", district: "Chennai", sro: "Mylapore", area_sqm: 0, centroid: [0, 0] });
const ecFacts = () => ({
  ec: { survey: "12", subdiv: "3", from: "1993-01-01", to: "2024-01-01", sro: "Poonamallee", nil: false, source: "tnreginet" },
  loans: { open_loans: 1, entries: [], loans: [{ doc_no: "1/2020", date: "2020-01-01", nature: "Mortgage", claimant: "Bank", amount: "100", status: "open", closed_by: [] }], verdict: "One loan is open." },
});

const summaryCalls = () => fetch.mock.calls.filter((c) => String(c[0]).includes("/report/summary"));
const NOW = new Date("2026-03-05T10:00:00Z");

beforeEach(() => {
  globalThis.fetch = vi.fn(() => new Promise(() => {}));
});
afterEach(() => {
  cleanup();
  useStore.getState().setReport(null);
  document.body.className = "";
});

describe("ReportPage", () => {
  it("renders the main sections for an on-map plot", () => {
    const p = onMap();
    const { container } = render(<ReportPage parcel={p} facts={ecFacts()} now={NOW} />);
    expect(container.querySelector("#landReport")).toBeTruthy();
    expect(container.querySelector("h1").textContent).toBe("Survey 12/3, Kovur.");
    expect(container.textContent).toContain(reportId(p, NOW).slice(3));
    expect(reportId(p, NOW)).toBe("LV-20260305-4242");
    expect(container.querySelector(".score .sn")).toBeTruthy();
    expect(container.textContent).toContain("Open loan");
    for (const h of ["Property", "Checked and clear", "Still open", "Recommended", "Not checked"]) expect(container.textContent).toContain(h);
    expect(container.querySelector("#rSketch")).toBeTruthy();
    expect(container.querySelector("#rSteps li")).toBeTruthy();
    expect(container.querySelector("#rBy").textContent).toBe("Summary wording: rules (no AI).");
    expect(container.querySelector("#rAi").textContent).toContain("AI is writing the summary…");
    expect(container.querySelectorAll("table.tb tr").length).toBeGreaterThan(1); // mortgage table
  });

  it("renders the uploaded-document variant (plot not on the map)", () => {
    const { container } = render(<ReportPage parcel={offMap()} facts={{}} now={NOW} />);
    expect(container.textContent).toContain("Not on map");
    expect(container.textContent).toContain("Registration office");
    expect(container.querySelector("#rSketch")).toBeNull();
    expect(container.textContent).toContain("the uploaded document only (plot not on the map)");
    expect(reportId(offMap(), NOW)).toMatch(/^LV-20260305-DOC\d{5}$/);
  });

  it("replaces the rule wording when the AI summary arrives, and shows the failure otherwise", () => {
    const p = onMap();
    const { container, rerender } = render(
      <ReportPage
        parcel={p}
        facts={{}}
        now={NOW}
        ai={{ j: { headline: "AI head", summary: "AI sum", to_confirm: [{ title: "T1", detail: "D1", source: "S1" }], next_steps: ["Step A"], written_by: "TestAI" } }}
      />,
    );
    expect(container.querySelector("#rHead").textContent).toBe("AI head");
    expect(container.querySelector("#rSum").textContent).toBe("AI sum");
    expect(container.querySelector("#rToc .toc b").textContent).toBe("T1");
    expect(container.querySelector("#rTocN").textContent).toBe("1");
    expect(container.querySelector("#rSteps li").textContent).toBe("Step A");
    expect(container.querySelector("#rAi").className).toBe("ai done");
    expect(container.querySelector("#rBy").textContent).toContain("written by TestAI");
    rerender(<ReportPage parcel={p} facts={{}} now={NOW} ai={{ error: "HTTP 500" }} />);
    expect(container.querySelector("#rAi").className).toBe("ai off");
    expect(container.querySelector("#rAi").title).toBe("HTTP 500");
    expect(container.querySelector("#rBy").textContent).toBe("Summary wording: rules (AI unavailable: HTTP 500).");
  });

  it("is light-only for now: no theme toggle, a saved dark choice is ignored", () => {
    localStorage.setItem("ff-atlas-theme", "dark");
    const { container } = render(<ReportPage parcel={onMap()} facts={{}} now={NOW} />);
    expect(container.querySelector("#landReport").dataset.theme).toBe("light");
    expect(container.querySelector("#rTheme")).toBeNull();
    localStorage.removeItem("ff-atlas-theme");
  });

  /* Dark theme switched off (see page/initialTheme.js). Restore this test when the toggle comes back:
  it("toggles and stores the theme", () => {
    localStorage.setItem("ff-atlas-theme", "light");
    const { container } = render(<ReportPage parcel={onMap()} facts={{}} now={NOW} />);
    const root = container.querySelector("#landReport");
    expect(root.dataset.theme).toBe("light");
    fireEvent.click(container.querySelector("#rTheme"));
    expect(root.dataset.theme).toBe("dark");
    expect(localStorage.getItem("ff-atlas-theme")).toBe("dark");
    expect(container.querySelector("#rTheme").getAttribute("aria-label")).toBe("Switch to light theme");
  });
  */

  it("title helper", () => {
    expect(reportTitle(onMap())).toBe("Survey 12/3, Kovur");
  });
});

describe("LandReportHost", () => {
  it("renders nothing without a report", () => {
    const { container } = render(<LandReportHost />);
    expect(container.innerHTML).toBe("");
  });

  it("opens the modal, portals the report into the iframe, snapshot strips inModal, and closes", async () => {
    render(<LandReportHost />);
    act(() => useStore.getState().setReport({ parcel: onMap(), facts: {} }));
    expect(document.querySelector("#rModal")).toBeTruthy();
    expect(document.body.classList.contains("rmOpen")).toBe(true);
    expect(document.querySelector("#rmTitle").textContent).toBe("Survey 12/3, Kovur");
    const frame = document.querySelector("#rmFrame");
    await waitFor(() => expect(frame.contentDocument.querySelector("#landReport h1")).toBeTruthy());
    expect(frame.contentDocument.body.className).toContain("inModal");
    const html = snapshot(frame.contentDocument);
    expect(html.startsWith("<!doctype html>")).toBe(true);
    expect(html).toContain('class="reportOpen"');
    expect(html).not.toContain("inModal\"");
    expect(html).toContain("Survey 12/3");
    expect(html).toContain("<script>");
    expect(frame.contentDocument.body.className).toContain("inModal"); // live doc untouched
    // the fetch for the AI summary was made once
    expect(summaryCalls()).toHaveLength(1);
    // Escape closes
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(document.querySelector("#rModal")).toBeNull());
    expect(document.body.classList.contains("rmOpen")).toBe(false);
  });

  it("aborts the AI request when closed and ignores it", async () => {
    render(<LandReportHost />);
    act(() => useStore.getState().setReport({ parcel: onMap(), facts: {} }));
    const signal = summaryCalls()[0][1].signal;
    expect(signal.aborted).toBe(false);
    fireEvent.click(document.querySelector("#rmClose"));
    expect(signal.aborted).toBe(true);
    expect(document.querySelector("#rModal")).toBeNull();
  });

  it("reopening for another plot cancels the previous request and shows the AI result of the new one", async () => {
    const calls = [];
    globalThis.fetch = vi.fn((url, init) => {
      if (!String(url).includes("/report/summary")) return new Promise(() => {}); // plot sketch neighbours
      return new Promise((res, rej) => {
        calls.push({ res, init });
        init.signal.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")));
      });
    });
    render(<LandReportHost />);
    act(() => useStore.getState().setReport({ parcel: onMap(), facts: {} }));
    const second = { ...onMap(), id: 999, survey_no: "55" };
    act(() => useStore.getState().setReport({ parcel: second, facts: {} }));
    expect(calls[0].init.signal.aborted).toBe(true);
    expect(calls[1].init.signal.aborted).toBe(false);
    expect(document.querySelector("#rmTitle").textContent).toBe("Survey 55/3, Kovur");
    await act(async () => {
      calls[1].res({ ok: true, status: 200, json: async () => ({ headline: "H", summary: "S", written_by: "Bot" }) });
    });
    await waitFor(() => expect(document.querySelector("#rmAi").textContent).toContain("Summary written by Bot"));
    expect(document.querySelector("#rmAi").className).toBe("rm-ai done");
  });

  it("shows an unavailable state when the summary request fails", async () => {
    globalThis.fetch = vi.fn(async () => ({ ok: false, status: 503, json: async () => ({ detail: "no key" }) }));
    render(<LandReportHost />);
    act(() => useStore.getState().setReport({ parcel: onMap(), facts: {} }));
    await waitFor(() => expect(document.querySelector("#rmAi").className).toBe("rm-ai off"));
    expect(document.querySelector("#rmAi").title).toBe("no key");
  });
});
