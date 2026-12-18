import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup, act, waitFor } from "@testing-library/react";

vi.mock("../lib/dataSource.js", async (orig) => ({
  ...(await orig()),
  DS: { meta: vi.fn(async () => ({ parcels: 123456, villages: 210, districts: [{ name: "A" }, { name: "B" }] })) },
}));
const site = vi.hoisted(() => ({ url: "" }));
vi.mock("../lib/site.js", () => ({
  get WEBSITE_URL() {
    return site.url;
  },
}));
// the map page's parts are stand-ins: this tests the page switch, not the map
vi.mock("../map/MapView.jsx", () => ({ default: () => <div id="map" /> }));
vi.mock("../panel/PlotPanel.jsx", () => ({ default: () => null }));
vi.mock("../components/ToolsPanel.jsx", () => ({ default: () => null }));
vi.mock("../docs/TngisBadge.jsx", () => ({ default: () => null }));
vi.mock("../docs/DialogHost.jsx", () => ({ default: () => null }));

const { useStore } = await import("../store/useStore.js");
const { DS } = await import("../lib/dataSource.js");
const { default: Home } = await import("./Home.jsx");
const { default: App } = await import("../App.jsx");
const { showParcel } = await import("../map/navigation.js");

const $ = (s) => document.querySelector(s);
const go = (hash) =>
  act(() => {
    location.hash = hash;
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });

beforeEach(() => {
  site.url = "";
  history.replaceState(null, "", "/");
  useStore.setState({ meta: null, dialog: null, parcel: null, mapApi: null });
  DS.meta.mockClear();
});
afterEach(cleanup);

describe("home page", () => {
  it("puts PlotChoice top-left, defaults to EC, lists one link per record under 'Or get one record on its own', each opening its tool", async () => {
    render(<Home />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Check any plot before you pay.");
    expect(document.querySelector(".home-brand-cell").textContent).toBe("PlotChoice");
    expect(screen.getByRole("heading", { level: 2, name: "Or get one record on its own" })).toBeTruthy();
    expect([...document.querySelectorAll("[data-record-link]")].map((b) => b.dataset.recordLink)).toEqual([
      "ec", "patta", "tngis", "fmb", "areg", "tslr", "guideline", "upload", "ecourts", "waqf", "rera", "cmda", "calculators",
    ]);
    expect(document.getElementById("homeActiveToolTitle")).toBeNull();
    expect(document.querySelector(".home-card")).toBeNull();
    fireEvent.click($('[data-record-link="ec"]'));
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Online EC (Encumbrance Certificate)");
    expect(document.querySelector('[data-home-tool="ec"]').className).toContain("active");
    expect(document.getElementById("homeStart").closest(".home-header")).toBeNull();
    expect(document.getElementById("homeStart").closest(".home-main")).toBeTruthy();
    fireEvent.click($("#homeAllRecords"));
    expect(document.querySelector(".home-card")).toBeNull();
    expect($('[data-record-link="ec"]')).toBeTruthy();
    expect(document.getElementById("homeTools")).toBeNull();
    await screen.findByText(/1,23,456 survey plots · 210 villages · 2 districts/);
  });
  it("links back to the website only when its address is set", () => {
    render(<Home />);
    expect($("#homeSite")).toBeNull();
    cleanup();
    site.url = "https://plotchoice.com";
    render(<Home />);
    expect($("#homeSite").getAttribute("href")).toBe("https://plotchoice.com");
  });
  it("Start opens the map page", () => {
    render(<Home />);
    fireEvent.click($('[data-record-link="ec"]'));
    fireEvent.click($("#homeStart"));
    expect(location.hash).toBe("#map");
  });

  it("shows distinct 4-step guide and glossary per tool, and manual selection without duplicate map buttons", async () => {
    render(<Home />);
    fireEvent.click($('[data-record-link="ec"]'));
    expect(screen.queryByText(/Key terms & glossary/)).toBeNull();
    fireEvent.click(screen.getByText(/Full guide & 4 steps/));
    expect(document.querySelectorAll(".home-guide-steps li").length).toBe(4);
    const ecGlossary = document.querySelector(".home-guide-glossary").textContent;
    expect(ecGlossary.length).toBeGreaterThan(20);

    fireEvent.click(document.querySelector('[data-home-tool="patta"]'));
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Patta / Chitta (Rural & Natham)");
    fireEvent.click(screen.getByText(/Full guide & 4 steps/));
    expect(document.querySelectorAll(".home-guide-steps li").length).toBe(4);
    const pattaGlossary = document.querySelector(".home-guide-glossary").textContent;
    expect(pattaGlossary).not.toBe(ecGlossary);
    expect(screen.getByLabelText("Manual District")).toBeTruthy();
    expect(screen.queryAllByText(/Pick plot on the map/).length).toBe(0);

    fireEvent.click(document.querySelector('[data-home-tool="ecourts"]'));
    fireEvent.click(screen.getByText(/Full guide & 4 steps/));
    const ecourtsGlossary = document.querySelector(".home-guide-glossary").textContent;
    expect(ecourtsGlossary).not.toBe(ecGlossary);
    expect(ecourtsGlossary).not.toBe(pattaGlossary);

    fireEvent.click(document.querySelector('[data-home-tool="quarry"]'));
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Quarry & Mining Proximity Check");
    expect(screen.getAllByText(/Pick plot on the map/).length).toBe(1);

    fireEvent.click(document.querySelector('[data-home-tool="guideline"]'));
    expect(document.querySelector('[data-home-tool="guideline"]').className).toContain("active");
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Guideline Value (TNREGINET)");

    fireEvent.click(document.querySelector('[data-home-tool="tngis"]'));
    expect(document.querySelector('[data-home-tool="tngis"]').className).toContain("active");

    expect(document.querySelector('[data-home-tool="site"]')).toBeNull();
    for (const id of ["soil", "road_widening", "power", "water", "flood", "groundwater", "shape", "aerodrome", "defence", "tasmac", "nearby"]) {
      expect(document.querySelector(`[data-home-tool="${id}"]`)).toBeTruthy();
    }
    fireEvent.click(document.querySelector('[data-home-tool="soil"]'));
    expect(document.querySelector('[data-home-tool="soil"]').className).toContain("active");
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Soil Type & Foundation Characteristics");
  });

  it("Calculators opens Tools inline without leaving the home page", async () => {
    render(<Home />);
    fireEvent.click(document.querySelector('[data-record-link="calculators"]'));
    expect(document.getElementById("homeActiveToolTitle").textContent).toBe("Calculators, Unit Converters & Glossary");
    expect(location.hash).toBe("");
  });
  it("does not ask for the coverage again when it is known, and hides it when the server is down", async () => {
    useStore.setState({ meta: { parcels: 5, villages: 1, districts: [] } });
    render(<Home />);
    expect(DS.meta).not.toHaveBeenCalled();
    expect($("#homeCover").textContent).toBe("5 survey plots · 1 villages");
    cleanup();
    useStore.setState({ meta: null });
    DS.meta.mockRejectedValueOnce(new Error("down"));
    render(<Home />);
    await waitFor(() => expect(DS.meta).toHaveBeenCalled());
    expect($("#homeCover")).toBeNull();
  });
});

describe("pages", () => {
  it("starts on the home page and does not load the map until Start", () => {
    render(<App />);
    expect($("#home")).toBeTruthy();
    expect($("#map")).toBeNull();
  });
  it("opens the map, keeps it while home is shown, and the logo goes home", () => {
    render(<App />);
    go("#map");
    expect($("#home")).toBeNull();
    expect($(".map-page").hidden).toBe(false);
    fireEvent.click($("#hdHome"));
    go(location.hash);
    expect($("#home")).toBeTruthy();
    expect($(".map-page").hidden).toBe(true); // kept, so the map stays where it was
    expect($("#map")).toBeTruthy();
  });
  it("a link to /#map opens straight on the map", () => {
    history.replaceState(null, "", "/#map");
    render(<App />);
    expect($("#home")).toBeNull();
    expect($("#map")).toBeTruthy();
  });
  it("a ?tool= link opens that tool on the home page", () => {
    history.replaceState(null, "", "/?tool=stamp");
    render(<App />);
    expect($("#home")).toBeTruthy();
    expect(useStore.getState().dialog).toMatchObject({ kind: "tools", props: { tool: "stamp" } });
    expect(location.search).toBe("");
  });
  it("a ?service= link opens the map page", async () => {
    history.replaceState(null, "", "/?service=ec");
    render(<App />);
    await waitFor(() => expect($(".map-page")?.hidden).toBe(false));
    expect(useStore.getState().dialog).toBeNull();
  });
  it("a plot found from Tools on the home page opens the map", () => {
    render(<App />);
    act(() => showParcel({ id: 1, centroid: [10.5, 78.5] }));
    expect(location.hash).toBe("#map");
    expect(useStore.getState().parcel.id).toBe(1);
  });
});
