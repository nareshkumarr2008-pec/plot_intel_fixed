import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";

vi.mock("../report/openReport.js", () => ({ openReport: vi.fn() }));
const calls = [];
vi.mock("../lib/api.js", () => ({
  enc: encodeURIComponent,
  getJSON: vi.fn(),
  api: vi.fn(async (path, body) => {
    calls.push([path, body]);
    if (path === "/api/docs/status") return { reachable: true };
    if (path.endsWith("/start-search")) return { session_id: "S1" };
    if (path.endsWith("/send-otp")) return { otp_confirmed: true };
    if (path.endsWith("/submit-otp"))
      return { status: "success", land: { verdict: "private" }, fields: { A: "1" }, rows: [] };
    throw new Error("unexpected " + path);
  }),
}));
const { useStore } = await import("../store/useStore.js");
const { default: EservicesDialog } = await import("./EservicesDialog.jsx");

const parcel = {
  id: 5,
  district: "D",
  taluk: "T",
  village: "V",
  survey_no: "12",
  subdiv: "",
  rev_codes: { district: "1", taluk: "2", village: "3" },
};

describe("EservicesDialog (areg)", () => {
  beforeEach(() => {
    calls.length = 0;
    localStorage.clear();
    useStore.setState({ parcel, facts: {}, chain: null });
  });
  it("loads details cleanly, starts eservices and sends OTP on Get OTP, saves the areg fact and shows the result", async () => {
    render(<EservicesDialog kind="areg" />);
    expect(screen.getByText("A-Register: land type")).toBeTruthy();
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/Plot details loaded/));
    expect(calls).toHaveLength(1);

    fireEvent.change(document.getElementById("xM"), { target: { value: "9876543210" } });
    fireEvent.click(document.getElementById("xGo"));
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/OTP requested for 98••••••10/));
    expect(calls[1][0]).toBe("/api/docs/areg/start-search");
    expect(calls[1][1]).toMatchObject({ survey_no: "12", sub_division: "-", district_code: "1", mobile_no: "9876543210" });
    expect(document.getElementById("xGo").textContent).toBe("Resend OTP");
    expect(localStorage.getItem("lv_mobile")).toBeNull();

    fireEvent.change(document.getElementById("xOtp"), { target: { value: "123456" } });
    fireEvent.click(document.getElementById("xOtpGo"));
    await waitFor(() => expect(document.querySelector("#xResult .loanbox.good")).toBeTruthy());
    const f = useStore.getState().getFacts(parcel);
    expect(f.areg.land).toEqual({ verdict: "private" });
    expect(f.areg.fields).toEqual({ A: "1" });
  });

  it("handles post-OTP captcha step returned by the new ViewChitta portal", async () => {
    const { api } = await import("../lib/api.js");
    api.mockImplementationOnce(async (path, body) => (calls.push([path, body]), { reachable: true }))
      .mockImplementationOnce(async (path, body) => (calls.push([path, body]), { session_id: "S2", otp_confirmed: true }))
      .mockImplementationOnce(async (path, body) => (calls.push([path, body]), { status: "captcha", captcha_image_base64: "CAPIMG", message: "Solve captcha" }))
      .mockImplementationOnce(async (path, body) => {
        calls.push([path, body]);
        return { status: "success", land: { verdict: "private" }, fields: { Survey: "12" }, rows: [] };
      });
    render(<EservicesDialog kind="areg" />);
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/Plot details loaded/));
    fireEvent.change(document.getElementById("xM"), { target: { value: "9876543210" } });
    fireEvent.click(document.getElementById("xGo"));
    await waitFor(() => expect(document.getElementById("xOtpBox").style.display).not.toBe("none"));
    fireEvent.change(document.getElementById("xOtp"), { target: { value: "123456" } });
    fireEvent.click(document.getElementById("xOtpGo"));
    await waitFor(() => expect(document.getElementById("xCap").src).toContain("CAPIMG"));
    fireEvent.change(document.getElementById("xCapTxt"), { target: { value: "17" } });
    fireEvent.click(document.getElementById("xCapGo"));
    await waitFor(() => expect(document.querySelector("#xResult .loanbox.good")).toBeTruthy());
    expect(calls.map(([p]) => p)).toEqual([
      "/api/docs/status",
      "/api/docs/areg/start-search",
      "/api/docs/areg/submit-otp",
      "/api/docs/areg/submit-captcha",
    ]);
  });

  it("keeps mobile editable while loading and renders neat sub-division buttons from portal error", async () => {
    const { api } = await import("../lib/api.js");
    let rejectStart;
    api.mockImplementationOnce(async () => ({ reachable: true }))
      .mockImplementationOnce(() => new Promise((_, rej) => { rejectStart = rej; }))
      .mockImplementationOnce(async () => ({ session_id: "S3" }));

    render(<EservicesDialog kind="fmb" forReport />);
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/Type your mobile number meanwhile/));
    expect(document.getElementById("xM").disabled).toBe(false);
    expect(document.querySelector("fieldset.docfs").disabled).toBe(false);

    rejectStart(new Error("Survey 85 has sub-divisions on eservices.tn.gov.in: 1A1, 1A2, 1B. Enter one in Sub-div and try again."));
    const btn = await screen.findByRole("button", { name: "1A2" });
    expect(screen.getByText(/Sub-division required/)).toBeTruthy();
    fireEvent.click(btn);
    expect(document.getElementById("xSub").value).toBe("1A2");

    fireEvent.click(document.getElementById("xRefresh"));
    expect(document.getElementById("xGo").textContent).toBe("Get OTP");
  });

  it("redirects core Chennai urban taluks (e.g. Aminjikarai) to TSLR and TNGIS without calling rural eservices", () => {
    useStore.setState({
      parcel: {
        id: 28,
        district: "Chennai",
        taluk: "Aminjikarai",
        village: "Aminjikarai",
        survey_no: "28",
        subdiv: "50",
        rev_codes: { district: "2", taluk: "5", village: "120" },
      },
    });
    render(<EservicesDialog kind="fmb" />);
    expect(calls).toHaveLength(0);
    expect(screen.getByText(/Aminjikarai taluk is an urban Town Survey area/)).toBeTruthy();
    expect(document.getElementById("xGo")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Open TSLR (town)" }));
    expect(useStore.getState().dialog).toMatchObject({ kind: "tslr", props: {} });
  });

  it("Patta opens eservices in a normal browser tab and parses an uploaded Patta PDF directly", async () => {
    const { api } = await import("../lib/api.js");
    api.mockImplementationOnce(async (path, body) => {
      calls.push([path, body]);
      return {
        kind: "patta",
        filename: "patta_12.pdf",
        method: "rules",
        patta: { fields: { District: "D", Survey: "12" }, rows: [], surveys: ["12"] },
      };
    });

    render(<EservicesDialog kind="patta" />);
    const link = document.getElementById("pOpenPortal");
    expect(link.getAttribute("href")).toBe("https://eservices.tn.gov.in/");
    expect(link.getAttribute("target")).toBe("_blank");

    const file = new File(["%PDF-1.4 test"], "patta_12.pdf", { type: "application/pdf" });
    fireEvent.change(document.getElementById("uFile"), { target: { files: [file] } });

    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/Patta read from patta_12.pdf/));
    expect(calls).toHaveLength(1);
    expect(calls[0][0]).toBe("/api/docs/upload/file");
    expect(calls[0][1]).toMatchObject({ kind: "patta", filename: "patta_12.pdf" });
    expect(useStore.getState().getFacts(parcel).patta).toMatchObject({
      source: "upload",
      filename: "patta_12.pdf",
      fields: { District: "D", Survey: "12" },
    });
  });
});
