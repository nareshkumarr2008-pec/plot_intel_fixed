import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, fireEvent, waitFor, within } from "@testing-library/react";

vi.mock("../lib/dataSource.js", async (orig) => ({
  ...(await orig()),
  DS: { findParcel: vi.fn(), searchVillages: vi.fn(async () => []), meta: vi.fn(async () => null) },
}));
const site = vi.hoisted(() => ({ url: "" }));
vi.mock("../lib/site.js", () => ({
  get WEBSITE_URL() {
    return site.url;
  },
}));

const { DS } = await import("../lib/dataSource.js");
const { useStore } = await import("../store/useStore.js");
const { default: ReportScreen } = await import("./ReportScreen.jsx");
const { shapePath } = await import("./PlotShape.jsx");
const { shareText } = await import("./ShareBar.jsx");
const { SAMPLE_PARCEL } = await import("./sampleReport.js");

const parcel = { ...SAMPLE_PARCEL, id: 42, village: "Kelambakkam", taluk: "Tiruporur", lgd: 629418, subdiv: "" };

beforeEach(() => {
  site.url = "";
  localStorage.clear();
  useStore.setState({ parcel: null, facts: {}, dialog: null, chain: null, group: [] });
  DS.findParcel.mockReset();
});
afterEach(cleanup);

describe("sample report", () => {
  it("says it is made up, gives a verdict line and the four sections", () => {
    render(<ReportScreen route={{ page: "sample" }} />);
    expect(screen.getByText(/Sample report\. The plot, the village and the records are made up\./)).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("S.No. 148/2, Example village");
    expect(document.querySelector(".vl-text").textContent).toMatch(/to check before you pay an advance\.$/);
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "Ownership",
      "Loans and court cases",
      "What you can build",
      "Location risks",
      "Before you pay",
    ]);
    expect(screen.queryByText("Get all records")).toBeNull();
    expect(screen.getByRole("button", { name: "Map" }).disabled).toBe(true);
  });

  it("never calls a plot safe", () => {
    render(<ReportScreen route={{ page: "sample" }} />);
    expect(document.body.textContent.toLowerCase()).not.toMatch(/\bsafe\b/);
  });
});

describe("live report", () => {
  it("shows the loading state, then the report, and makes the plot the selected one", async () => {
    DS.findParcel.mockResolvedValue(parcel);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148" }} />);
    expect(screen.getByText("Reading the map records…")).toBeTruthy();
    await screen.findByText("S.No. 148, Kelambakkam");
    expect(DS.findParcel).toHaveBeenCalledWith("629418", "148");
    expect(useStore.getState().parcel).toBe(parcel);
    expect(document.querySelector(".vl-text").textContent).toBe("Get 2 more records to finish the check.");
    expect(screen.getByText(/checks done/).textContent).toMatch(/^\d+ of \d+ checks done\. The rest need the records below\.$/);
  });

  it("offers every record in one run, the ones that finish the check first, and each one on its own", async () => {
    DS.findParcel.mockResolvedValue(parcel);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148" }} />);
    await screen.findByText("Get all records");
    const ownership = screen.getByRole("heading", { name: "Ownership" }).closest("section");
    expect(within(ownership).getAllByText("One more step").length).toBeGreaterThan(0);
    const steps = [...document.querySelectorAll(".one-more")].map((li) => li.dataset.step);
    expect(new Set(steps).size).toBe(steps.length);
    expect(document.querySelector(".rs-all p").textContent).toBe(
      "6 records, one after another, starting with the 2 that finish the check. Some sites ask for a captcha or an OTP."
    );
    fireEvent.click(screen.getByText("Get all records"));
    const chain = useStore.getState().chain;
    expect(chain.stay).toBe(true);
    expect(chain.steps).toEqual(["ec", "patta", "tngis", "gv", "waqf", "areg"]);
    expect(useStore.getState().dialog.kind).toBe("ec");
  });

  it("opens one record's dialog from its card, and the run ends on this screen", async () => {
    DS.findParcel.mockResolvedValue(parcel);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148" }} />);
    await screen.findByText("Get all records");
    const card = document.querySelector('.one-more[data-step="waqf"]');
    fireEvent.click(within(card).getByRole("button", { name: "Get it now" }));
    expect(useStore.getState().dialog.kind).toBe("waqf");
    const { advance } = await import("../docs/chain.js");
    advance();
    expect(useStore.getState().chain).toBeNull();
    expect(useStore.getState().report).toBeFalsy();
  });

  it("says when the survey is not on the map", async () => {
    DS.findParcel.mockResolvedValue(null);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148/9" }} />);
    await screen.findByText("Survey 148/9 is not on the 2024 survey map of this village.");
    expect(screen.getByRole("button", { name: "Find it on the map" })).toBeTruthy();
  });

  it("explains a parent-survey match", async () => {
    DS.findParcel.mockResolvedValue({ ...parcel, match: "parent", requested: "148/9" });
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148/9" }} />);
    await screen.findByText(/Survey 148\/9 is not drawn on the map yet\. This report is for survey 148/);
  });

  it("offers Try again when the server is down", async () => {
    DS.findParcel.mockRejectedValueOnce(new Error("down")).mockResolvedValueOnce(parcel);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148" }} />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    await screen.findByText("S.No. 148, Kelambakkam");
  });

  it("shows the offline bar", async () => {
    DS.findParcel.mockResolvedValue(parcel);
    render(<ReportScreen route={{ page: "report", village: "629418", survey: "148" }} />);
    await screen.findByText("S.No. 148, Kelambakkam");
    fireEvent(window, new Event("offline"));
    await waitFor(() => expect(screen.getByText("You're offline. Results so far are kept.")).toBeTruthy());
  });

  it("links to the website only when its address is set", async () => {
    site.url = "https://plotchoice.com";
    render(<ReportScreen route={{ page: "sample" }} />);
    expect(screen.getByText("Find a plot").getAttribute("href")).toBe("https://plotchoice.com/buy?s=LAND");
    expect(screen.getByText("Get a lawyer to review").getAttribute("href")).toBe("https://plotchoice.com/contact");
  });
});

describe("helpers", () => {
  it("draws the plot outline inside the box", () => {
    const d = shapePath(parcel.geometry);
    expect(d.startsWith("M")).toBe(true);
    const nums = d.match(/-?\d+(\.\d+)?/g).map(Number);
    expect(Math.min(...nums)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...nums)).toBeLessThanOrEqual(96);
    expect(shapePath(null)).toBe("");
  });

  it("the WhatsApp message carries no link", () => {
    const t = shareText("Land check, S.No. 148, Kelambakkam", "Get 2 more records to finish the check.");
    expect(t).not.toMatch(/https?:/);
    expect(t).toContain("attached as a PDF");
  });
});
