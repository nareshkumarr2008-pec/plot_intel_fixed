import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";

const calls = [];
const SAMPLE_RERA = {
  id: "r1",
  authority: "RERA",
  number: "TNRERA/11/BLG/0292/2026",
  permit: "",
  title: "Silver Oak",
  kind: "Building",
  date: "27-08-2026",
  year: "2026",
  promoter: "Gowtham Housing",
  details: "S.No. 472pt of Singanallur Village",
  approval: "CMDA/PP/NHRB/C/0650/2024 permit OL-01520",
  completion: "17.04.2030",
  status: "Progress",
  documents: [
    { label: "Form C registration certificate", url: "https://rera.tn.gov.in/formcqr/abc" },
    { label: "Unsafe", url: "https://evil.example/x.pdf" },
  ],
  sourceUrl: "https://rera.tn.gov.in/registered-building/tn",
  fetchedAt: "2026-12-07T07:46:15Z",
};

const SAMPLE_CMDA = {
  id: "c1",
  authority: "CMDA",
  number: "CMDA/PP/NHRB/C/0650/2024",
  permit: "OL-01520",
  title: "Non High Rise Buildings · OL-01520",
  kind: "Non High Rise Buildings",
  date: "25-01-2025",
  year: "2025",
  promoter: "",
  details: "",
  approval: "",
  completion: "",
  status: "Listed in approval register",
  documents: [{ label: "Approved Plan", url: "https://www.cmdachennai.gov.in/pdfs/plan.pdf" }],
  sourceUrl: "https://www.cmdachennai.gov.in/OnlinePPAApprovalDetails/2025.html",
  fetchedAt: "2026-12-07T07:46:11Z",
};

vi.mock("../lib/api.js", () => ({
  enc: encodeURIComponent,
  getJSON: vi.fn(),
  api: vi.fn(async (path, body) => {
    calls.push([path, body]);
    if (path === "/api/docs/status") return { reachable: true };
    if (path === "/api/docs/rera-cmda/search") {
      const auth = body.authority || "RERA";
      const items = auth === "CMDA" ? [SAMPLE_CMDA] : [SAMPLE_RERA];
      return {
        authority: auth,
        total: items.length,
        page: 1,
        page_size: 10,
        items,
        kinds: auth === "CMDA" ? ["Non High Rise Buildings"] : ["Building", "Layout"],
        years: ["2026", "2025"],
        counts: { CMDA: 1707, RERA: 13399 },
        generated_at: "2026-12-07T07:46:15Z",
        coverage: "Coverage text",
        sources: [],
      };
    }
    if (path === "/api/docs/rera-cmda/refresh") return { running: false, message: "Done" };
    if (path === "/api/docs/rera-cmda/status") return { running: false, message: "Done", counts: { CMDA: 1707, RERA: 13399 } };
    throw new Error("unexpected " + path);
  }),
}));

const { useStore } = await import("../store/useStore.js");
const { default: ReraCmdaDialog } = await import("./ReraCmdaDialog.jsx");

const parcel = {
  id: 11,
  district: "Coimbatore",
  taluk: "Coimbatore South",
  village: "Singanallur",
  survey_no: "472",
  subdiv: "",
};

describe("ReraCmdaDialog", () => {
  beforeEach(() => {
    calls.length = 0;
    localStorage.clear();
    useStore.setState({ parcel, facts: {}, chain: null });
  });

  it("renders RERA-only dialog for RERA, saves plot match, and renders CMDA-only dialog for CMDA", async () => {
    const { unmount } = render(<ReraCmdaDialog authority="RERA" />);
    expect(screen.getByText("RERA (TNRERA)")).toBeTruthy();
    expect(document.getElementById("rcTabCmda")).toBeNull();
    await waitFor(() => expect(screen.getByText("TNRERA/11/BLG/0292/2026")).toBeTruthy());
    expect(calls[1][0]).toBe("/api/docs/rera-cmda/search");
    expect(calls[1][1]).toMatchObject({ authority: "RERA", query: "Singanallur" });

    fireEvent.click(screen.getByRole("button", { name: "View" }));
    await waitFor(() => expect(document.getElementById("rcDetail")).toBeTruthy());
    expect(screen.getByRole("link", { name: "Form C registration certificate" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Unsafe" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Match to this plot" }));
    expect(useStore.getState().getFacts(parcel).rera.selected.number).toBe("TNRERA/11/BLG/0292/2026");
    unmount();

    render(<ReraCmdaDialog authority="CMDA" />);
    expect(screen.getByText("CMDA approvals")).toBeTruthy();
    expect(document.getElementById("rcTabRera")).toBeNull();
    await waitFor(() => expect(screen.getByText("CMDA/PP/NHRB/C/0650/2024")).toBeTruthy());
    expect(screen.getByRole("button", { name: "Permit OL-01520" })).toBeTruthy();
  });
});
