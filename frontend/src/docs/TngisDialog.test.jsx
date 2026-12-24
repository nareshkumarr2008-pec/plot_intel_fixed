import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";

vi.mock("../report/openReport.js", () => ({ openReport: vi.fn() }));
const lookups = [];
const logins = [];
const logouts = [];
let statusResp = { configured: true, logged_in: true, has_env_creds: false, mobile_hint: "" };
vi.mock("../lib/api.js", () => ({
  enc: encodeURIComponent,
  getJSON: vi.fn(),
  api: vi.fn(async (path, body) => {
    if (path === "/api/docs/status") return { reachable: true };
    if (path === "/api/docs/tngis/status") return statusResp;
    if (path === "/api/docs/tngis/login") {
      logins.push(body);
      return { status: "captcha", captcha_image_base64: "ZmFrZQ==" };
    }
    if (path === "/api/docs/tngis/logout") {
      logouts.push(body);
      statusResp = { configured: true, logged_in: false, has_env_creds: false, mobile_hint: "" };
      return { status: "logged_out" };
    }
    if (path === "/api/docs/tngis/register/start") {
      return { status: "captcha", step: 1, captcha_image_base64: "data:image/png;base64,ZmFrZQ==" };
    }
    if (path === "/api/docs/tngis/lookup") {
      lookups.push(body);
      if (body.survey_no === "404") throw new Error("Could not open this plot in the GI Viewer");
      if (body.survey_no === "505") {
        return {
          status: "success",
          record_kind: body.record_kind || "fmb",
          info: { survey: "505", subdiv: "" },
          fmb_error: "FMB sketch could not be generated on GI Viewer.",
        };
      }
      if (body.survey_no === "606") {
        return {
          status: "success",
          record_kind: body.record_kind,
          info: { ulpin: "ULPIN-HIDE", lgd: "999999", survey: "606", subdiv: "1" },
          land_details_rows: [
            ["Patta No", "88"],
            ["Land Type", "நஞ்சை"],
            ["Extent", "0 - 10.00"],
            ["Tax", "15"],
          ],
          owners: [
            ["Sl.No", "Owner"],
            ["1", "ச. குமார்"],
          ],
          land: { verdict: "private", labels: ["Nanjai (Wet)"] },
        };
      }
      return { status: "success", info: { survey: body.survey_no, subdiv: "" }, owners: [], patta: {} };
    }
    throw new Error("unexpected " + path);
  }),
}));
const findParcel = vi.fn(async (lgd, survey) => ({
  id: 2,
  lgd,
  district: "Kanchipuram",
  taluk: "Kundrathur",
  village: "Sirumathur",
  survey_no: survey,
  subdiv: "",
  centroid: [12.9015, 80.0156],
}));
vi.mock("../lib/dataSource.js", () => ({ DS: { findParcel } }));

const { useStore } = await import("../store/useStore.js");
const { default: TngisDialog } = await import("./TngisDialog.jsx");

describe("<TngisDialog>", () => {
  beforeEach(() => {
    lookups.length = 0;
    logins.length = 0;
    logouts.length = 0;
    statusResp = { configured: true, logged_in: true, has_env_creds: false, mobile_hint: "" };
    findParcel.mockClear();
    useStore.setState({
      parcel: {
        id: 1,
        lgd: "629287",
        district: "Kanchipuram",
        taluk: "Kundrathur",
        village: "Sirumathur",
        survey_no: "101",
        subdiv: "",
        centroid: [12.904006, 80.016745],
      },
      facts: {},
      chain: null,
    });
  });

  it("resolves the new parcel centroid when the user edits the survey number before fetching", async () => {
    render(<TngisDialog recordKind="patta" />);
    await waitFor(() => expect(document.getElementById("gFetch")).toBeTruthy());

    fireEvent.change(document.getElementById("gSv"), { target: { value: "109" } });
    fireEvent.click(document.getElementById("gFetch"));

    await waitFor(() => expect(lookups).toHaveLength(1));
    expect(findParcel).toHaveBeenCalledWith("629287", "109");
    expect(lookups[0]).toMatchObject({ survey_no: "109", lat: 12.9015, lon: 80.0156 });
    await waitFor(() => expect(useStore.getState().parcel.id).toBe(2));
    expect(useStore.getState().getFacts({ id: 2 }).patta).toBeTruthy();
  });

  it("renders Existing User and New User login options when signed out without env creds", async () => {
    statusResp = { configured: true, logged_in: false, has_env_creds: false, mobile_hint: "" };
    render(<TngisDialog recordKind="patta" />);

    await waitFor(() => expect(document.getElementById("tngisAuthPanel")).toBeTruthy());
    expect(document.getElementById("gModeExisting")).toBeTruthy();
    expect(document.getElementById("gModeNew")).toBeTruthy();

    fireEvent.click(document.getElementById("gModeNew"));
    await waitFor(() => expect(document.getElementById("tngisRegisterForm")).toBeTruthy());
    const regLink = document.getElementById("gRegisterLink");
    expect(regLink).toBeTruthy();
    expect(regLink.getAttribute("href")).toBe("https://tngis.tn.gov.in/apps/gi_viewer/index.html");

    fireEvent.click(document.getElementById("gModeExisting"));
    fireEvent.change(document.getElementById("gMob"), { target: { value: "9876543210" } });
    fireEvent.change(document.getElementById("gPwd"), { target: { value: "secret123" } });
    fireEvent.click(document.getElementById("gCredsGo"));

    await waitFor(() => expect(logins).toHaveLength(1));
    expect(logins[0]).toEqual({ mobile: "9876543210", password: "secret123" });
    await waitFor(() => expect(document.getElementById("gCap")).toBeTruthy());
  });

  it("switches account via logout and returns to the login chooser", async () => {
    render(<TngisDialog recordKind="patta" />);
    await waitFor(() => expect(document.getElementById("gSwitchAccount")).toBeTruthy());

    fireEvent.click(document.getElementById("gSwitchAccount"));
    await waitFor(() => expect(logouts).toHaveLength(1));
    await waitFor(() => expect(document.getElementById("tngisAuthPanel")).toBeTruthy());
  });

  it("shows eservices portal and Patta link when lookup fails to fetch Patta / FMB", async () => {
    render(<TngisDialog recordKind="fmb" />);
    await waitFor(() => expect(document.getElementById("gFetch")).toBeTruthy());

    fireEvent.change(document.getElementById("gSv"), { target: { value: "404" } });
    findParcel.mockResolvedValueOnce({
      id: 3,
      lgd: "629287",
      district: "Kanchipuram",
      taluk: "Kundrathur",
      village: "Sirumathur",
      survey_no: "404",
      subdiv: "",
      centroid: [12.901, 80.015],
    });
    fireEvent.click(document.getElementById("gFetch"));

    await waitFor(() => expect(document.getElementById("tngisEservicesFallback")).toBeTruthy());
    expect(document.getElementById("tngisEservicesPortalLink").getAttribute("href")).toBe(
      "https://eservices.tn.gov.in/",
    );
    expect(document.getElementById("tngisEservicesPattaLink").getAttribute("href")).toBe(
      "https://eservices.tn.gov.in/login/ViewChitta.html",
    );
  });

  it("displays fmb_error in the PlotChoice status banner instead of a false success message", async () => {
    render(<TngisDialog recordKind="fmb" />);
    await waitFor(() => expect(document.getElementById("gFetch")).toBeTruthy());

    fireEvent.change(document.getElementById("gSv"), { target: { value: "505" } });
    findParcel.mockResolvedValueOnce({
      id: 4,
      lgd: "629287",
      district: "Kanchipuram",
      taluk: "Kundrathur",
      village: "Sirumathur",
      survey_no: "505",
      subdiv: "",
      centroid: [12.901, 80.015],
    });
    fireEvent.click(document.getElementById("gFetch"));

    await waitFor(() => {
      const errs = document.querySelectorAll(".dstatus .derr");
      expect(errs).toHaveLength(1);
      expect(errs[0].textContent).toContain("FMB sketch could not be generated on GI Viewer.");
    });
    expect(document.body.textContent).not.toContain("Read from the TNGIS GI Viewer");
  });

  it("shows only Patta No, Land type, Extent (sq ft/sq m), and English owner in Patta view", async () => {
    render(<TngisDialog recordKind="patta" />);
    await waitFor(() => expect(document.getElementById("gFetch")).toBeTruthy());

    fireEvent.change(document.getElementById("gSv"), { target: { value: "606" } });
    findParcel.mockResolvedValueOnce({
      id: 5,
      lgd: "629287",
      district: "Kanchipuram",
      taluk: "Kundrathur",
      village: "Sirumathur",
      survey_no: "606",
      subdiv: "1",
      centroid: [12.901, 80.015],
    });
    fireEvent.click(document.getElementById("gFetch"));

    await waitFor(() => expect(document.body.textContent).toContain("Patta No."));
    expect(document.body.textContent).toContain("88");
    expect(document.body.textContent).toContain("Nanjai (Wet)");
    expect(document.body.textContent).toContain("sq ft");
    expect(document.body.textContent).toContain("sq m");
    expect(document.body.textContent).toContain("S. Kumar");
    expect(document.body.textContent).not.toContain("ULPIN-HIDE");
    expect(document.body.textContent).not.toContain("999999");
  });

  it("highlights only Land type in A-Register view", async () => {
    render(<TngisDialog recordKind="areg" />);
    await waitFor(() => expect(document.getElementById("gFetch")).toBeTruthy());

    fireEvent.change(document.getElementById("gSv"), { target: { value: "606" } });
    findParcel.mockResolvedValueOnce({
      id: 6,
      lgd: "629287",
      district: "Kanchipuram",
      taluk: "Kundrathur",
      village: "Sirumathur",
      survey_no: "606",
      subdiv: "1",
      centroid: [12.901, 80.015],
    });
    fireEvent.click(document.getElementById("gFetch"));

    await waitFor(() => expect(document.querySelector(".loanbox")).toBeTruthy());
    expect(document.querySelector(".loanbox").textContent).toContain("Nanjai (Wet)");
    expect(document.body.textContent).not.toContain("ULPIN-HIDE");
    expect(document.body.textContent).not.toContain("S. Kumar");
  });
});
