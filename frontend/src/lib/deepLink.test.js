import { describe, it, expect, vi, beforeEach } from "vitest";

vi.mock("../map/navigation.js", () => ({ goTo: vi.fn(async () => ({ id: 1 })) }));

const { parseLink, openLink, SERVICES, STANDALONE, TOOL_IDS } = await import("./deepLink.js");
const { TOOLS } = await import("../docs/ToolsDialog.jsx");
const { KINDS } = await import("../docs/DialogHost.jsx");
const { goTo } = await import("../map/navigation.js");
const { useStore } = await import("../store/useStore.js");
const { DS } = await import("./dataSource.js");

beforeEach(() => {
  history.replaceState(null, "", "/");
  location.hash = "";
  useStore.setState({ dialog: null, mapApi: null, parcel: null });
  goTo.mockClear();
});

describe("parseLink", () => {
  it("reads a service, which needs a plot", () => {
    expect(parseLink("?service=ec")).toEqual({ dialog: ["ec", {}], name: "EC" });
    expect(parseLink("?service=FMB")).toEqual({ dialog: ["eservices", { kind: "fmb" }], name: "FMB" });
    expect(parseLink("?service=cmda")).toEqual({ dialog: ["reraCmda", { authority: "CMDA" }], name: "CMDA approvals" });
  });

  it("reads tools and upload, which need no plot", () => {
    expect(parseLink("?tool=stamp")).toEqual({ dialog: ["tools", { tool: "stamp" }], standalone: true });
    expect(parseLink("?service=upload")).toEqual({ dialog: ["upload", {}], standalone: true });
  });

  it("reads a plot, alone or with a service", () => {
    expect(parseLink("?village=630123&survey=12/3A")).toEqual({ plot: { village: "630123", survey: "12/3A" } });
    expect(parseLink("?village=630123&survey=12/3A&service=ec")).toEqual({
      plot: { village: "630123", survey: "12/3A" },
      dialog: ["ec", {}],
      name: "EC",
    });
  });

  it("ignores unknown or partial links", () => {
    expect(parseLink("")).toBeNull();
    expect(parseLink("?service=nope")).toBeNull();
    expect(parseLink("?service=toString")).toBeNull();
    expect(parseLink("?tool=nope")).toBeNull();
    expect(parseLink("?village=630123")).toBeNull();
  });

  it("names only dialogs and tools that exist", () => {
    for (const [kind] of [...Object.values(SERVICES), ...Object.values(STANDALONE)]) expect(KINDS[kind]).toBeTruthy();
    expect(TOOL_IDS).toEqual(TOOLS.map((t) => t.id));
  });
});

describe("openLink", () => {
  it("opens a tool on the spot and clears the link from the address bar", async () => {
    history.replaceState(null, "", "/?tool=area&utm=x");
    await openLink();
    expect(useStore.getState().dialog).toMatchObject({ kind: "tools", props: { tool: "area" } });
    expect(location.search).toBe("?utm=x");
    expect(location.hash).toBe("");
  });

  it("opens a service on the first plot chosen, and only once", async () => {
    history.replaceState(null, "", "/?service=guideline");
    useStore.setState({ mapApi: {}, parcel: null });
    await openLink();
    expect(location.hash).toBe("#map");
    expect(useStore.getState().hint).toMatch(/Guideline value opens/);
    expect(useStore.getState().dialog).toBeNull();
    useStore.setState({ parcel: { id: 7 } });
    expect(useStore.getState().dialog).toMatchObject({ kind: "guideline" });
    useStore.setState({ dialog: null, parcel: { id: 8 } });
    expect(useStore.getState().dialog).toBeNull();
  });

  it("opens a service for the plot in the link once it is found", async () => {
    history.replaceState(null, "", "/?village=630123&survey=45&service=ec");
    useStore.setState({ mapApi: {} });
    await openLink();
    expect(goTo).toHaveBeenCalledWith("630123", "45");
    expect(useStore.getState().dialog).toMatchObject({ kind: "ec" });
  });

  it("opens no service when the plot is not found", async () => {
    goTo.mockResolvedValueOnce(null);
    history.replaceState(null, "", "/?village=630123&survey=999&service=ec");
    useStore.setState({ mapApi: {} });
    await openLink();
    expect(useStore.getState().dialog).toBeNull();
  });

  it("opens the map and goes to the plot once the map is ready", async () => {
    history.replaceState(null, "", "/?village=630123&survey=45&service=ec");
    const done = openLink();
    await Promise.resolve();
    expect(location.hash).toBe("#map");
    expect(goTo).not.toHaveBeenCalled();
    useStore.setState({ mapApi: {} });
    await done;
    expect(goTo).toHaveBeenCalledWith("630123", "45");
    expect(location.search).toBe("");
  });

  it("opens the buyer report for a plot without a service", async () => {
    history.replaceState(null, "", "/?village=630123&survey=12/3A");
    await openLink();
    expect(location.hash).toBe("#report/630123/12%2F3A");
    expect(goTo).not.toHaveBeenCalled();
    expect(location.search).toBe("");
  });

  it("finds the village by name and district", async () => {
    const spy = vi.spyOn(DS, "searchVillages").mockResolvedValue([
      { code: 629418, name: "Kelambakkam", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", district: "Vellore" },
    ]);
    history.replaceState(null, "", "/?village=Kelambakkam&district=Chengalpattu&survey=148");
    await openLink();
    expect(location.hash).toBe("#report/629418/148");
    spy.mockRestore();
  });

  it("fills in the home search with the villages to pick from when the name fits several", async () => {
    const both = [
      { code: 629418, name: "Kelambakkam", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", district: "Vellore" },
    ];
    const spy = vi.spyOn(DS, "searchVillages").mockResolvedValue([...both, { code: 5, name: "Kelambakkam East", district: "Vellore" }]);
    history.replaceState(null, "", "/?village=Kelambakkam&survey=148");
    await openLink();
    expect(location.hash).toBe("");
    expect(useStore.getState().homeSearch).toEqual({ text: "Kelambakkam", district: "", survey: "148", matches: both });
    useStore.setState({ homeSearch: null });
    spy.mockRestore();
  });

  it("does the same for a service link, and keeps the service to open after the pick", async () => {
    const both = [
      { code: 629418, name: "Kelambakkam", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", district: "Vellore" },
    ];
    const spy = vi.spyOn(DS, "searchVillages").mockResolvedValue(both);
    history.replaceState(null, "", "/?village=Kelambakkam&survey=148&service=ec");
    await openLink();
    expect(location.hash).toBe("");
    expect(useStore.getState().homeSearch).toEqual({
      text: "Kelambakkam",
      district: "",
      survey: "148",
      matches: both,
      service: { dialog: ["ec", {}], name: "EC" },
    });
    expect(useStore.getState().dialog).toBeNull();
    useStore.setState({ homeSearch: null });
    spy.mockRestore();
  });

  it("does nothing without a link", async () => {
    await openLink();
    expect(useStore.getState().dialog).toBeNull();
    expect(location.hash).toBe("");
  });
});
