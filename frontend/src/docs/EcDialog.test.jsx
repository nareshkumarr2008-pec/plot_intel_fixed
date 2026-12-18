import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, configure, fireEvent, render, screen, waitFor } from "@testing-library/react";

configure({ asyncUtilTimeout: 5000 });

const calls = [];
let responses = {};
vi.mock("../lib/api.js", async (orig) => ({
  ...(await orig()),
  api: vi.fn(async (path, body) => {
    calls.push([path, body]);
    const key = Object.keys(responses).find((k) => path.startsWith(k));
    if (!key) throw new Error("no mock for " + path);
    const r = responses[key];
    return typeof r === "function" ? r(path, body) : r;
  }),
}));
const advance = vi.fn();
vi.mock("./chain.js", async (orig) => ({ ...(await orig()), advance: (...a) => advance(...a) }));
const openReport = vi.fn();
vi.mock("../report/openReport.js", () => ({ openReport: (...a) => openReport(...a) }));

import { useStore } from "../store/useStore.js";
import EcDialog from "./EcDialog.jsx";

const parcel = {
  id: 7,
  village: "Ilupur",
  taluk: "Ilupur",
  district: "Pudukkottai",
  survey_no: "12",
  subdiv: "",
};
const H = {
  z1: { label: "Zone 1", districts: { d1: { label: "Pudukkottai", sros: { s1: { label: "Ilupur" } } } } },
};
const match = {
  zone_code: "z1",
  district_code: "d1",
  sro_code: "s1",
  village_code: "v1",
  village: "Ilupur",
  sro: "Ilupur",
  district: "Pudukkottai",
  score: 1,
  in_hint_district: true,
};
const base = () => ({
  "/api/docs/status": { reachable: true },
  "/api/docs/ec/hierarchy": H,
  "/api/docs/ec/find-village": { matches: [match] },
  "/api/docs/ec/villages": { v1: { label: "Ilupur" } },
  "/api/docs/ec/start-search": { session_id: "S", captcha_image_base64: "AAA" },
});

beforeEach(() => {
  calls.length = 0;
  advance.mockClear();
  openReport.mockClear();
  localStorage.clear();
  useStore.setState({ parcel, facts: { 7: {} }, chain: null, dialog: { kind: "ec", props: {}, n: 1 } });
});
afterEach(cleanup);

describe("EcDialog", () => {
  it("auto-picks the SRO, starts the search, stores a nil EC and advances the chain", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": { status: "success", nil: true, message: "No docs", ec_start_date: "2000-01-01" },
    };
    useStore.setState({ chain: { steps: ["ec", "tngis"], i: 0 } });
    render(<EcDialog forReport />);
    expect(screen.getByText("Land report · step 1 of 2 · EC")).toBeTruthy();

    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    expect(screen.getByLabelText("Zone").className).toBe("auto");
    expect(screen.getByLabelText("Village").value).toBe("0");
    const start = calls.find(([u]) => u === "/api/docs/ec/start-search")[1];
    expect(start).toMatchObject({ zone_code: "z1", sro_code: "s1", village_code: "v1", survey_no: "12", sub_division: "" });
    expect(screen.getByText("Type the characters shown in the image.")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Nil EC")).toBeTruthy());
    const F = useStore.getState().getFacts(parcel);
    expect(F.ec).toMatchObject({ nil: true, sro: "Ilupur", reg_village: "Ilupur", from: "2000-01-01", survey: "12" });
    expect(F.loans.method).toBe("nil EC");
    expect(F.subdiv_used).toBeUndefined();
    expect(screen.getByText("Search again")).toBeTruthy();

    await waitFor(() => expect(advance).toHaveBeenCalledTimes(1), { timeout: 5000 });
    expect(openReport).not.toHaveBeenCalled();
  }, 10000);

  it("the pending advance is cancelled when the dialog closes", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": { status: "success", nil: true, message: "No docs" },
    };
    useStore.setState({ chain: { steps: ["ec", "tngis"], i: 0 } });
    const { unmount } = render(<EcDialog forReport />);
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Nil EC")).toBeTruthy());
    unmount();
    await new Promise((r) => setTimeout(r, 2800));
    expect(advance).not.toHaveBeenCalled();
    expect(openReport).not.toHaveBeenCalled();
  }, 10000);

  it("shows and stores the parent surveys the portal added to the search", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/start-search": { session_id: "S", captcha_image_base64: "AAA", parent_surveys: ["12/1", "12"] },
      "/api/docs/ec/submit-captcha": { status: "success", nil: true, message: "No docs" },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Searched with parent surveys 12/1, 12")).toBeTruthy());
    expect(useStore.getState().getFacts(parcel).ec.parent_surveys).toEqual(["12/1", "12"]);
  }, 10000);

  it("PDF result: loan check goes to the store; no chain opens the report", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": { status: "success", pdf: true, download_url: "/api/docs/ec/download/x" },
      "/api/docs/ec/loans/x": {
        verdict: "1 open loan",
        open_loans: 1,
        method: "rules",
        loans: [{ doc_no: "5/2020", date: "d", nature: "Mortgage", claimant: "Bank", amount: "10", status: "open" }],
      },
    };
    render(<EcDialog forReport />);
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    fireEvent.keyDown(screen.getByLabelText("Captcha"), { key: "Enter" });
    await waitFor(() => expect(screen.getByText("1 open loan")).toBeTruthy());
    expect(screen.getByText("OPEN")).toBeTruthy();
    expect(screen.getByText("Download EC PDF").getAttribute("download")).toBe("EC_Ilupur_S12.pdf");
    expect(useStore.getState().getFacts(parcel).loans.open_loans).toBe(1);
    await waitFor(() => expect(openReport).toHaveBeenCalledWith({ force: true }), { timeout: 3000 });
    expect(useStore.getState().dialog).toBeNull();
  }, 10000);

  it("joint EC: the other surveys go into the same search, and each gets the EC and the loan check", async () => {
    const p2 = { ...parcel, id: 8, survey_no: "12", subdiv: "2" };
    const p3 = { ...parcel, id: 9, survey_no: "14", subdiv: "" };
    responses = {
      ...base(),
      "/api/docs/ec/start-search": { session_id: "J1", captcha_image_base64: "AAA", joint_surveys: ["12/2", "14"] },
      "/api/docs/ec/submit-captcha": { status: "success", pdf: true, download_url: "/api/docs/ec/download/j" },
      "/api/docs/ec/loans/j": { verdict: "No loans", open_loans: 0, method: "rules", loans: [], entries: [] },
    };
    useStore.setState({ group: [parcel, p2, p3], facts: { 7: {}, 8: {}, 9: {} }, chain: { steps: [{ k: "ec", id: 7, with: [8, 9] }], i: 0 } });
    render(<EcDialog forReport joint={[8, 9]} />);
    expect(document.querySelector("#eJoint").textContent).toContain("One EC for 3 surveys: S.No. 12 and S.No. 12/2, S.No. 14");
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    const start = calls.find(([u]) => u === "/api/docs/ec/start-search")[1];
    expect(start.extra_surveys).toEqual([
      { survey_no: "12", sub_division: "2" },
      { survey_no: "14", sub_division: "" },
    ]);
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("One EC for S.No. 12, 12/2, 14")).toBeTruthy());
    await waitFor(() => expect(useStore.getState().getFacts(p3).loans?.verdict).toBe("No loans"));
    const S = useStore.getState();
    expect(S.getFacts(parcel).ec).toMatchObject({ survey: "12", subdiv: "", joint: ["12", "12/2", "14"], joint_id: "J1" });
    expect(S.getFacts(p2).ec).toMatchObject({ survey: "12", subdiv: "2", joint_id: "J1", download_url: "/api/docs/ec/download/j" });
    expect(S.getFacts(p3).ec).toMatchObject({ survey: "14", joint_id: "J1" });
    expect(S.getFacts(parcel).loans.verdict).toBe("No loans");
    await waitFor(() => expect(advance).toHaveBeenCalledTimes(1), { timeout: 3000 });
  }, 10000);

  it("joint EC: a survey the portal did not add keeps no EC", async () => {
    const p2 = { ...parcel, id: 8, survey_no: "12", subdiv: "2" };
    responses = {
      ...base(),
      "/api/docs/ec/start-search": { session_id: "J2", captcha_image_base64: "AAA", joint_surveys: [] },
      "/api/docs/ec/submit-captcha": { status: "success", nil: true, message: "No docs" },
    };
    useStore.setState({ group: [parcel, p2], facts: { 7: {}, 8: {} } });
    render(<EcDialog forReport joint={[8]} />);
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Nil EC")).toBeTruthy());
    expect(useStore.getState().getFacts(p2).ec).toBeUndefined();
    expect(useStore.getState().getFacts(parcel).ec.joint).toBeUndefined();
  }, 10000);

  it("joint EC over 200 entries: offers one EC per survey", async () => {
    const p2 = { ...parcel, id: 8, survey_no: "12", subdiv: "2" };
    responses = {
      ...base(),
      "/api/docs/ec/start-search": { session_id: "J3", captcha_image_base64: "AAA", joint_surveys: ["12/2"] },
      "/api/docs/ec/submit-captcha": { status: "too_many", message: "over 200" },
    };
    useStore.setState({ group: [parcel, p2], facts: { 7: {}, 8: {} } });
    render(<EcDialog forReport joint={[8]} />);
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(document.querySelector("#eSplit")).toBeTruthy());
    expect(document.querySelector("#eResult").textContent).toContain("Surveys 12, 12/2 together have more than 200");
  }, 10000);

  it("off-map plot: facts stay out of the store and go to onFacts / the report", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": { status: "success", nil: true, message: "No docs" },
    };
    const onFacts = vi.fn();
    const off = { ...parcel, id: null, geometry: null };
    render(<EcDialog forReport parcel={off} facts={{ patta: { x: 1 } }} onFacts={onFacts} />);
    expect(screen.getByText("Land report")).toBeTruthy();
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Nil EC")).toBeTruthy());
    const facts = onFacts.mock.calls.at(-1)[0];
    expect(facts.patta).toEqual({ x: 1 });
    expect(facts.ec.nil).toBe(true);
    expect(facts.loans.open_loans).toBe(0);
    expect(useStore.getState().facts[null]).toBeUndefined();
    await waitFor(() => expect(openReport).toHaveBeenCalledWith({ force: true, parcel: off, facts }), { timeout: 5000 });
    expect(advance).not.toHaveBeenCalled();
  }, 10000);

  it("too many entries: shows the options and lets the user shorten the period", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": { status: "too_many", message: "over 200" },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("This EC is too big to show on screen")).toBeTruthy());
    expect(screen.getByText("Add the sub-division")).toBeTruthy();
    fireEvent.click(screen.getByText("Set the last 13 years"));
    expect(screen.getByText(/Period set to the last 13 years/)).toBeTruthy();
    const d = new Date();
    d.setFullYear(d.getFullYear() - 13);
    const pad = (n) => String(n).padStart(2, "0");
    // local date, as the date input shows it (toISOString would give the UTC day around midnight)
    expect(screen.getByLabelText("From").value).toBe(`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`);
  }, 10000);

  it("too many entries with parent surveys: lets the user exclude parent surveys on the next search", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/start-search": { session_id: "S", captcha_image_base64: "AAA", parent_surveys: ["12"] },
      "/api/docs/ec/submit-captcha": { status: "too_many", message: "over 200" },
    };
    useStore.setState({ parcel: { ...parcel, subdiv: "540" } });
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText("Exclude parent surveys")).toBeTruthy());
    fireEvent.click(screen.getByText("Exclude parent surveys"));
    expect(screen.getByText(/Parent surveys excluded/)).toBeTruthy();
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() =>
      expect(calls.filter(([u]) => u === "/api/docs/ec/start-search")).toHaveLength(2),
    );
    const secondStart = calls.filter(([u]) => u === "/api/docs/ec/start-search")[1][1];
    expect(secondStart.include_parent_surveys).toBe(false);
  }, 10000);

  it("no exact SRO match: guesses by name, offers alternatives, does not auto-start", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/find-village": { matches: [{ ...match, score: 0.8, village: "Ilupur Pudur" }] },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByText(/Couldn't find this village/)).toBeTruthy());
    expect(screen.getByText(/Ilupur Pudur · Ilupur SRO/)).toBeTruthy();
    expect(screen.getByLabelText("Registration district").className).toBe("auto");
    expect(calls.some(([u]) => u === "/api/docs/ec/start-search")).toBe(false);
  }, 10000);

  it("uncached village: auto-picks Zone, District, SRO, Village without fetching captcha, or falls back to dropdowns when village missing", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/find-village": { matches: [] },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    expect(screen.getByLabelText("Zone").className).toBe("auto");
    expect(calls.some(([u]) => u === "/api/docs/ec/start-search")).toBe(false);
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());

    cleanup();
    calls.length = 0;
    responses = {
      ...base(),
      "/api/docs/ec/find-village": { matches: [] },
      "/api/docs/ec/villages": { v9: { label: "Totally Different Village" } },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByText(/Pick the village/)).toBeTruthy());
    expect(screen.getByLabelText("SRO").className).toBe("auto");
    expect(screen.getByLabelText("Village").value).toBe("");
    expect(calls.some(([u]) => u === "/api/docs/ec/start-search")).toBe(false);
  }, 10000);

  it("auto-loads details without selection mode toggle or immediate captcha fetch, letting user review or override manually", async () => {
    responses = { ...base() };
    render(<EcDialog />);
    expect(screen.queryByRole("group", { name: "Selection mode" })).toBeNull();
    expect(screen.queryByText("Auto-detect (Automation)")).toBeNull();
    expect(screen.queryByText("Manual selection")).toBeNull();
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    expect(calls.some(([u]) => u === "/api/docs/ec/start-search")).toBe(false);

    fireEvent.change(screen.getByLabelText("Zone"), { target: { value: "0" } });
    fireEvent.change(screen.getByLabelText("Registration district"), { target: { value: "0" } });
    fireEvent.change(screen.getByLabelText("SRO"), { target: { value: "0" } });
    await waitFor(() => expect(screen.getByLabelText("Village").querySelectorAll("option").length).toBeGreaterThan(1));
    expect(screen.getByLabelText("Zone").className).toBe("");
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
  }, 10000);

  it("allows changing period presets and editing dates/options before and after Get captcha", async () => {
    responses = { ...base() };
    render(<EcDialog />);
    const expected13From = `${new Date().getFullYear() - 13}-01-01`;
    expect(screen.getByLabelText("From").value).toBe(expected13From);
    expect(screen.queryByLabelText("Auto-fetch captcha")).toBeNull();

    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());

    // Changing period after captcha arrived re-enables Get captcha and hides the stale captcha
    fireEvent.click(screen.getByText("Last 30 years"));
    expect(screen.getByLabelText("From").value).toBe(`${new Date().getFullYear() - 30}-01-01`);
    expect(screen.getByText("Get captcha").disabled).toBe(false);
    expect(screen.queryByAltText("Captcha image")).toBeNull();

    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());

    fireEvent.click(screen.getByText("Last 5 years"));
    expect(screen.getByLabelText("From").value).toBe(`${new Date().getFullYear() - 5}-01-01`);
    expect(screen.getByText("Get captcha").disabled).toBe(false);
  }, 10000);

  it("shows date-availability retry notices as an info callout instead of a red error", async () => {
    responses = {
      ...base(),
      "/api/docs/ec/submit-captcha": {
        status: "retry",
        message: "tnreginet.gov.in has EC data for this village only from 01-Jan-2013 to 27-Feb-2023. The dates are now 01-Jan-2013 to 27-Feb-2023. Type the new captcha and submit again.",
        captcha_image_base64: "BBB",
        ec_start_date: "2013-01-01",
        ec_end_date: "2023-02-27",
      },
    };
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await waitFor(() => expect(screen.getByAltText("Captcha image")).toBeTruthy());
    fireEvent.change(screen.getByLabelText("Captcha"), { target: { value: "abc" } });
    await waitFor(() => expect(screen.getByLabelText("Captcha").value).toBe("abc"));
    fireEvent.click(screen.getByText("Submit"));
    await waitFor(() => expect(screen.getByText(/Type the new captcha and submit again/)).toBeTruthy());
    const note = screen.getByText(/Type the new captcha and submit again/);
    expect(note.className).toBe("dnote");
  }, 10000);
});
