// The EC dialog and the village's other registration offices: the lookup after an EC, the second search at the
// other office (its own captcha), the loans read across both ECs, and a report run waiting for it.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, configure, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { joinedParts, officeChoice, officeFact, otherOfficesQuery } from "./ecLogic.js";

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
vi.mock("../report/openReport.js", () => ({ openReport: () => {} }));

import { useStore } from "../store/useStore.js";
import EcDialog from "./EcDialog.jsx";

const parcel = { id: 7, village: "Padappai", taluk: "Kundrathur", district: "Kancheepuram", survey_no: "148", subdiv: "1" };
const H = { z1: { label: "Chengalpattu", districts: { d1: { label: "Chennai South", sros: { s1: { label: "Padappai" } } } } } };
const match = {
  ...{ zone_code: "z1", district_code: "d1", sro_code: "s1", village_code: "v1", village: "Padappai", sro: "Padappai" },
  ...{ district: "Chennai South", score: 1, in_hint_district: true },
};
const old = {
  ...{ zone_code: "z1", zone: "Chengalpattu", district_code: "d2", district: "Tambaram", sro_code: "s9:1" },
  ...{ sro: "Tambaram Joint 1", village_code: "v9", village: "Padappai", closed: false, shared_villages: 12 },
};
const joinedLoans = {
  verdict: "All loans in this EC have a matching receipt/release.",
  open_loans: 0,
  method: "rules",
  loans: [{ doc_no: "1150/1990", status: "closed", closed_by: ["77/1996"], office: "Tambaram Joint 1" }],
  entries: [{ doc_no: "1150/1990", office: "Tambaram Joint 1" }, { doc_no: "77/1996", office: "Padappai" }],
  offices: ["Padappai", "Tambaram Joint 1"],
};
let sessions;
const responsesFor = (second) => ({
  "/api/docs/status": { reachable: true },
  "/api/docs/ec/hierarchy": H,
  "/api/docs/ec/find-village": { matches: [match] },
  "/api/docs/ec/villages": { v1: { label: "Padappai" } },
  "/api/docs/ec/other-offices": { village: "Padappai", listed: true, offices: [old] },
  "/api/docs/ec/start-search": () => ({ session_id: sessions.shift(), captcha_image_base64: "AAA" }),
  "/api/docs/ec/submit-captcha": (u, b) =>
    b.session_id === "S" ? { status: "success", pdf: true, download_url: "/api/docs/ec/download/S" } : second,
  "/api/docs/ec/loans/S": { verdict: "1 loan(s) with no release in this EC.", open_loans: 1, method: "rules", loans: [], entries: [] },
  "/api/docs/ec/loans-joined": joinedLoans,
});

beforeEach(() => {
  calls.length = 0;
  sessions = ["S", "T"];
  advance.mockClear();
  localStorage.clear();
  useStore.setState({ parcel, facts: { 7: {} }, chain: null, dialog: { kind: "ec", props: {}, n: 1 } });
});
afterEach(cleanup);

const typeCaptcha = async (prefix) => {
  await waitFor(() => expect(document.getElementById(`${prefix}CapBox`).style.display).toBe(""));
  // The box can render again after it shows (a new captcha image): look the input up on every try.
  await waitFor(() => {
    const input = document.getElementById(`${prefix}CapTxt`);
    if (input.value !== "abc") fireEvent.change(input, { target: { value: "abc" } });
    expect(document.getElementById(`${prefix}CapTxt`).value).toBe("abc");
  });
  fireEvent.click(document.getElementById(`${prefix}CapGo`));
};

describe("other offices of the village", () => {
  it("offers the old office, searches it with its own captcha and reads the loans across both ECs", async () => {
    responses = responsesFor({ status: "success", pdf: true, download_url: "/api/docs/ec/download/T" });
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await typeCaptcha("e");

    await waitFor(() => expect(document.getElementById("eOffices")).toBeTruthy());
    expect(document.getElementById("eOffices").textContent).toContain("Padappai is also on the list of Tambaram Joint 1.");
    const lookup = calls.find(([u]) => u.startsWith("/api/docs/ec/other-offices"))[0];
    expect(lookup).toBe("/api/docs/ec/other-offices?zone_code=z1&district_code=d1&sro_code=s1&village_code=v1&village=Padappai");
    let F = useStore.getState().getFacts(parcel);
    expect(F.ec_offices).toEqual({
      for: F.ec.when,
      village: "Padappai",
      offices: [{ sro: "Tambaram Joint 1", district: "Tambaram", village: "Padappai", closed: false, status: "open" }],
    });

    fireEvent.click(screen.getByText("Search Tambaram Joint 1 too"));
    await typeCaptcha("eo");
    await waitFor(() => expect(screen.getByText("EC read together with this one")).toBeTruthy());
    const start = calls.filter(([u]) => u === "/api/docs/ec/start-search")[1][1];
    expect(start).toMatchObject({ sro: "Tambaram Joint 1", sro_code: "s9:1", district_code: "d2", village_code: "v9", survey_no: "148", sub_division: "1" });
    const joined = calls.find(([u]) => u === "/api/docs/ec/loans-joined")[1];
    expect(joined).toEqual({ parts: [{ session_id: "S", office: "Padappai" }, { session_id: "T", office: "Tambaram Joint 1" }] });

    F = useStore.getState().getFacts(parcel);
    expect(F.loans).toEqual(joinedLoans);
    expect(F.ec_offices.offices[0]).toMatchObject({ status: "searched", download_url: "/api/docs/ec/download/T" });
    expect(F.ec_offices.offices[0].sid).toBeUndefined();
    expect(document.getElementById("eoJoined").textContent).toBe(`Across the ECs: ${joinedLoans.verdict}`);
  }, 15000);

  it("a report run waits for the other office and goes on once it is searched", async () => {
    responses = responsesFor({ status: "success", nil: true, message: "No docs" });
    useStore.setState({ chain: { steps: ["ec", "tngis"], i: 0 } });
    render(<EcDialog forReport />);
    await typeCaptcha("e");
    await waitFor(() => expect(screen.getByText("Search Tambaram Joint 1 too")).toBeTruthy());
    await new Promise((r) => setTimeout(r, 1200));
    expect(advance).not.toHaveBeenCalled();

    fireEvent.click(screen.getByText("Search Tambaram Joint 1 too"));
    await typeCaptcha("eo");
    await waitFor(() => expect(screen.getByText("Nil EC: nothing registered there")).toBeTruthy());
    expect(calls.some(([u]) => u === "/api/docs/ec/loans-joined")).toBe(false);
    expect(useStore.getState().getFacts(parcel).ec_offices.offices[0].status).toBe("nil");
    await waitFor(() => expect(advance).toHaveBeenCalledTimes(1), { timeout: 3000 });
  }, 15000);

  it("a new EC search clears the offices of the last one", async () => {
    responses = responsesFor({ status: "success", nil: true, message: "No docs" });
    render(<EcDialog />);
    await waitFor(() => expect(screen.getByLabelText("Village").value).toBe("0"));
    fireEvent.click(screen.getByText("Get captcha"));
    await typeCaptcha("e");
    await waitFor(() => expect(document.getElementById("eOffices")).toBeTruthy());
    fireEvent.click(screen.getByText("Search again"));
    await waitFor(() => expect(document.getElementById("eOffices")).toBeNull());
  }, 15000);
});

describe("ecLogic for other offices", () => {
  it("builds the lookup query, the search choice, the stored fact and the joined parts", () => {
    const opt = (label, value) => ({ label, value });
    expect(otherOfficesQuery({ z: opt("Z", "z 1"), d: opt("D", "d1"), s: opt("S", "s1:1"), v: opt("Agaram A", "v1") })).toBe(
      "zone_code=z%201&district_code=d1&sro_code=s1%3A1&village_code=v1&village=Agaram%20A",
    );
    expect(officeChoice(old)).toEqual({
      z: opt("Chengalpattu", "z1"),
      d: opt("Tambaram", "d2"),
      s: opt("Tambaram Joint 1", "s9:1"),
      v: opt("Padappai", "v9"),
    });
    expect(officeFact({ ...old, status: "searched", sid: "T", download_url: "/d/T", from: "a", to: "b" })).toEqual({
      ...{ sro: "Tambaram Joint 1", district: "Tambaram", village: "Padappai", closed: false, status: "searched" },
      ...{ download_url: "/d/T", from: "a", to: "b" },
    });
    const main = { sid: "S", pdf: true, ec: { sro: "Padappai" } };
    const offices = [{ sro: "A", status: "searched", sid: "T" }, { sro: "B", status: "nil", sid: "U" }, { sro: "C", status: "open" }];
    expect(joinedParts(main, offices)).toEqual([{ session_id: "S", office: "Padappai" }, { session_id: "T", office: "A" }]);
    expect(joinedParts({ ...main, pdf: false }, offices)).toEqual([{ session_id: "T", office: "A" }]);
  });
});
