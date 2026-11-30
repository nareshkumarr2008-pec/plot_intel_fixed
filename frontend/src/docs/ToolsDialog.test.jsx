import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, fireEvent, cleanup, waitFor, act } from "@testing-library/react";

vi.mock("../map/navigation.js", () => ({ goTo: vi.fn() }));
vi.mock("../lib/dataSource.js", () => ({ DS: { findSro: vi.fn(), searchVillages: vi.fn() } }));

const { default: ToolsDialog, TOOLS } = await import("./ToolsDialog.jsx");
const { useStore } = await import("../store/useStore.js");
const { DS } = await import("../lib/dataSource.js");
const { goTo } = await import("../map/navigation.js");

const $ = (sel) => document.querySelector(sel);
const type = (sel, value) => fireEvent.change($(sel), { target: { value } });
const resRow = (table, th) => [...$(table).querySelectorAll("tr")].find((tr) => tr.querySelector("th")?.textContent.startsWith(th));

beforeEach(() => {
  useStore.setState({ parcel: null, dialog: null });
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("Tools menu", () => {
  it("lists every tool by group and opens one, with a way back", () => {
    render(<ToolsDialog />);
    const buttons = [...document.querySelectorAll("#toolsMenu [data-tool]")];
    expect(buttons.map((b) => b.dataset.tool)).toEqual(TOOLS.map((t) => t.id));
    expect([...document.querySelectorAll("#toolsMenu h4")].map((h) => h.textContent)).toEqual(["Calculators", "Converters", "Lookups", "Reference"]);
    fireEvent.click($('[data-tool="area"]'));
    expect($("#tool-area")).toBeTruthy();
    fireEvent.click($("#toolsBack"));
    expect($("#toolsMenu")).toBeTruthy();
  });
  it("opens straight on a tool and every tool renders", () => {
    for (const t of TOOLS) {
      render(<ToolsDialog tool={t.id} />);
      expect($(`#tool-${t.id}`)).toBeTruthy();
      cleanup();
    }
  });
  it("the header button opens it", async () => {
    const { default: Header } = await import("../components/Header.jsx");
    render(<Header />);
    fireEvent.click($("#hdTools"));
    expect(useStore.getState().dialog.kind).toBe("tools");
  });
});

describe("converters", () => {
  it("area: 1 cent in every unit", () => {
    render(<ToolsDialog tool="area" />);
    expect($('#areaRes [data-unit="sqft"] td').textContent).toBe("435.6 sq ft");
    type("#areaAmt", "100");
    expect($('#areaRes [data-unit="acre"] td').textContent).toBe("1 acre");
    expect($('#areaRes [data-unit="cent"]')).toBeNull(); // the unit itself is not repeated
    type("#areaAmt", "x");
    expect($("#areaRes")).toBeNull();
  });
  it("length: chain to metres", () => {
    render(<ToolsDialog tool="length" />);
    fireEvent.change($("#lenFrom"), { target: { value: "chain" } });
    expect($('#lenRes [data-unit="m"] td').textContent).toBe("20.1168 m");
  });
  it("price: per sq ft to per cent, and the total for a plot", () => {
    render(<ToolsDialog tool="price" />);
    type("#prAmt", "4500");
    expect($('#prRes [data-unit="cent"] td').textContent).toBe("₹19,60,200");
    type("#prArea", "2");
    expect($("#prTotal").textContent).toBe("Total price: ₹39,20,400");
  });
});

describe("calculators", () => {
  it("stamp duty on the guideline value when it is higher", () => {
    render(<ToolsDialog tool="stamp" />);
    type("#sdPrice", "45,00,000");
    type("#sdRate", "2500");
    type("#sdArea", "2000");
    type("#sdBuilding", "500000");
    expect(resRow("#sdRes", "Charged on").textContent).toContain("₹55,00,000");
    expect(resRow("#sdRes", "Stamp duty").querySelector("td").textContent).toBe("₹3,85,000");
    expect(resRow("#sdRes", "Registration fee").querySelector("td").textContent).toBe("₹1,10,000");
    expect(resRow("#sdRes", "Total").textContent).toContain("₹4,95,000");
  });
  it("stamp duty with a total guideline value", () => {
    render(<ToolsDialog tool="stamp" />);
    type("#sdPrice", "6000000");
    fireEvent.click(document.querySelectorAll('input[name="sdGv"]')[1]);
    type("#sdGvTotal", "5000000");
    expect(resRow("#sdRes", "Total").textContent).toContain("₹5,40,000");
  });
  it("capital gains: shows both choices and the lower tax", () => {
    render(<ToolsDialog tool="gains" />);
    type("#cgBought", "2005-05-01");
    type("#cgSold", "2026-05-01");
    type("#cgCost", "500000");
    type("#cgPrice", "3000000");
    const res = $("#cgRes");
    expect(res.textContent).toContain("More than 24 months");
    expect(res.textContent).toContain("12.5% without indexation");
    expect(res.textContent).toContain("CII 117 → 384");
    expect(resRow("#cgRes table", "Lower tax").textContent).toContain("20% with indexation");
  });
  it("capital gains: bought before 2001 asks for the 2001 value; bad dates are explained", () => {
    render(<ToolsDialog tool="gains" />);
    type("#cgBought", "1999-01-01");
    expect(document.querySelector('label[for="cgCost"]').textContent).toContain("1 April 2001");
    type("#cgSold", "1998-01-01");
    type("#cgPrice", "100");
    expect($(".derr").textContent).toContain("after the purchase date");
  });
  it("building value", () => {
    render(<ToolsDialog tool="building" />);
    type("#bvArea", "1000");
    fireEvent.change($("#bvRateUnit"), { target: { value: "sqft" } });
    type("#bvRate", "2000");
    type("#bvAge", "10");
    type("#bvDepr", "1");
    expect(resRow("#bvRes", "Building value").textContent).toContain("₹18,00,000");
  });
});

describe("lookups", () => {
  it("find your SRO: prefilled from the selected plot, best match first", async () => {
    useStore.setState({ parcel: { village: "Mangadu A", district: "Kanchipuram", survey_no: "244" } });
    DS.findSro.mockResolvedValue({
      indexed_villages: 9000,
      matches: [
        { zone_code: "1", zone: "Chennai", district_code: "20001", district: "Chennai South", sro_code: "a", sro: "Kunrathur", village_code: "289", village: "Mangadu", score: 0.9, in_hint_district: false },
        { zone_code: "1", zone: "Chennai", district_code: "50003", district: "Kancheepuram", sro_code: "b", sro: "Sriperumbudur", village_code: "2", village: "Mangadu A", score: 0.95, in_hint_district: true },
      ],
    });
    render(<ToolsDialog tool="sro" />);
    expect($("#sroVillage").value).toBe("Mangadu A");
    fireEvent.click($("#sroGo"));
    await waitFor(() => expect($("#sroRes")).toBeTruthy());
    expect(DS.findSro).toHaveBeenCalledWith("Mangadu A", "Kanchipuram");
    expect($("#sroRes tr.tl-best").textContent).toContain("Sriperumbudur");
  });
  it("find your SRO: not found and short names", async () => {
    DS.findSro.mockResolvedValue({ indexed_villages: 9000, matches: [] });
    render(<ToolsDialog tool="sro" />);
    type("#sroVillage", "ab");
    fireEvent.click($("#sroGo"));
    expect($(".derr").textContent).toContain("at least 3 letters");
    type("#sroVillage", "Nowhere");
    fireEvent.click($("#sroGo"));
    await waitFor(() => expect($("#sroNone").textContent).toContain("9,000"));
  });
  it("find your SRO: shows the server's error", async () => {
    DS.findSro.mockRejectedValue(new Error("The document fetcher is not reachable"));
    render(<ToolsDialog tool="sro" />);
    type("#sroVillage", "Mangadu");
    fireEvent.click($("#sroGo"));
    await waitFor(() => expect($(".derr").textContent).toContain("not reachable"));
  });
  it("find property owner: the selected plot opens the Patta dialog", () => {
    useStore.setState({ parcel: { village: "Mangadu A", survey_no: "244" } });
    render(<ToolsDialog tool="owner" />);
    expect($("#ownSelected").textContent).toContain("survey 244");
    fireEvent.click($("#ownUseSelected"));
    expect(useStore.getState().dialog).toMatchObject({ kind: "eservices", props: { kind: "patta" } });
  });
  it("find property owner: village + survey finds the plot, then opens the Patta dialog", async () => {
    vi.useFakeTimers();
    DS.searchVillages.mockResolvedValue([{ code: "1234", name: "Mangadu A", taluk: "Kundrathur", district: "Kanchipuram" }]);
    goTo.mockResolvedValue({ id: 1 });
    render(<ToolsDialog tool="owner" />);
    fireEvent.click($("#ownGo"));
    expect($("#ownMsg").textContent).toContain("Choose the village");
    type("#ownVillage", "Mangadu");
    await act(async () => {
      vi.advanceTimersByTime(250);
    });
    vi.useRealTimers();
    await waitFor(() => expect($("#ownList button")).toBeTruthy());
    fireEvent.click($("#ownList button"));
    type("#ownSurvey", "244");
    fireEvent.click($("#ownGo"));
    await waitFor(() => expect(useStore.getState().dialog?.kind).toBe("eservices"));
    expect(goTo).toHaveBeenCalledWith("1234", "244");
  });
  it("find property owner: survey not found", async () => {
    vi.useFakeTimers();
    DS.searchVillages.mockResolvedValue([{ code: "1234", name: "Mangadu A", taluk: "Kundrathur" }]);
    goTo.mockResolvedValue(null);
    render(<ToolsDialog tool="owner" />);
    type("#ownVillage", "Mangadu");
    await act(async () => {
      vi.advanceTimersByTime(250);
    });
    vi.useRealTimers();
    await waitFor(() => expect($("#ownList button")).toBeTruthy());
    fireEvent.click($("#ownList button"));
    type("#ownSurvey", "99999");
    fireEvent.click($("#ownGo"));
    await waitFor(() => expect($("#ownMsg").textContent).toContain("was not found in Mangadu A"));
    expect(useStore.getState().dialog).toBeNull();
  });
  it("glossary: groups, search in English and Tamil", () => {
    render(<ToolsDialog tool="glossary" />);
    expect([...document.querySelectorAll("#glList h4")].length).toBeGreaterThan(2);
    type("#glQ", "poramboke");
    expect($('#glList [data-term="Poramboke"]')).toBeTruthy();
    expect(document.querySelectorAll("#glList h4")).toHaveLength(0);
    type("#glQ", "நத்தம்");
    expect($("#glList dt").textContent).toContain("Natham");
    type("#glQ", "qqqq");
    expect($("#glList").textContent).toContain("No word matches");
  });
});

describe("the automatic TNGIS login prompt", () => {
  it("does not replace the Tools dialog the person opened", async () => {
    vi.useFakeTimers();
    const apiMod = await import("../lib/api.js");
    const spy = vi.spyOn(apiMod, "api").mockResolvedValue({ configured: true, logged_in: false });
    window.sessionStorage.clear();
    const { default: TngisBadge } = await import("./TngisBadge.jsx");
    useStore.getState().openDialog("tools", {});
    render(<TngisBadge />);
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    vi.useRealTimers();
    await waitFor(() => expect(useStore.getState().tngis.configured).toBe(true));
    expect(useStore.getState().dialog.kind).toBe("tools");
    expect(window.sessionStorage.getItem("pc_tngis_asked")).toBeNull();
    spy.mockRestore();
  });
});

describe("phone header", () => {
  it("keeps --header-h equal to the header's height, so the map starts below it", async () => {
    let observed = null;
    const callbacks = [];
    globalThis.ResizeObserver = class {
      constructor(cb) {
        callbacks.push(cb);
      }
      observe(el) {
        observed = el;
      }
      disconnect() {}
    };
    const { default: Header } = await import("../components/Header.jsx");
    const { unmount } = render(<Header />);
    expect(observed.tagName).toBe("HEADER");
    observed.getBoundingClientRect = () => ({ height: 158.4 });
    callbacks.forEach((cb) => cb());
    expect(document.documentElement.style.getPropertyValue("--header-h")).toBe("159px");
    unmount();
    delete globalThis.ResizeObserver;
  });
});
