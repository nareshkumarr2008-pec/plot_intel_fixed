// EC across office changes in the report: the "EC from every office" check, the office on entries read from another
// office's EC, the second EC PDF in the downloads.
import { render, cleanup } from "@testing-library/react";
import { BUILTIN_CHECKS as CHECKS } from "./logic/checkDefs.js";
import { recital } from "./logic/deedSchedule.js";
import { originalDocs } from "./sections.js";
import { EcBody } from "./page/cards/EcBody.jsx";
import { EC_CHECKS } from "./logic/blockModel.js";

afterEach(cleanup);

const WHEN = "2026-12-18T09:00:00.000Z";
const ec = { when: WHEN, sro: "Padappai", reg_village: "Padappai", survey: "148", from: "1995-01-01", to: "2026-12-17" };
const office = (status, extra = {}) => ({ sro: "Tambaram Joint 1", district: "Tambaram", village: "Padappai", closed: false, status, ...extra });
const run = (f) => CHECKS.find((c) => c.id === "ec_offices").resolve({ survey_no: "148" }, f);

describe("EC from every office of the village", () => {
  it("is not checked without an EC, or when the offices were not looked up", () => {
    expect(run({}).status).toBe("not_checked");
    const r = run({ ec });
    expect(r.status).toBe("not_checked");
    expect(r.badge).toBe("Not looked up");
  });
  it("ignores a lookup made for an earlier EC", () => {
    expect(run({ ec, ec_offices: { for: "2026-01-01T00:00:00.000Z", village: "Padappai", offices: [office("open")] } }).status).toBe(
      "not_checked",
    );
  });
  it("is clear when no other office lists the village", () => {
    expect(run({ ec, ec_offices: { for: WHEN, village: "Padappai", offices: [] } })).toMatchObject({
      status: "clear",
      finding: "No earlier or later office found for Padappai",
    });
  });
  it("asks for the other office's EC while it is not searched", () => {
    const r = run({ ec, ec_offices: { for: WHEN, village: "Padappai", offices: [office("open", { closed: true })] } });
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("moderate");
    expect(r.finding).toBe("Padappai is also on the list of Tambaram Joint 1 (a closed office): the EC from there is not in this report");
    expect(r.action).toMatch(/^Get the EC for the same survey and period from Tambaram Joint 1/);
  });
  it("is clear once every office is searched, a nil EC included", () => {
    const r = run({
      ec,
      ec_offices: { for: WHEN, village: "Padappai", offices: [office("searched"), office("nil", { sro: "Chittamur_Closed" })] },
    });
    expect(r).toMatchObject({ status: "clear", finding: "EC searched at Padappai and Tambaram Joint 1 and Chittamur_Closed, and read together", badge: "3 offices" });
  });
  it("is one of the EC checks a joint EC shows once", () => {
    expect(EC_CHECKS).toContain("ec_offices");
  });
});

describe("entries from another office", () => {
  it("the deed recital names the office the deed was registered at", () => {
    expect(recital({ doc_no: "812/1988", nature: "Sale Deed", office: "Tambaram Joint 1" }, "Tambaram Joint 1")).toContain(
      "document 812/1988, registered at Tambaram Joint 1 SRO.",
    );
  });
  it("the downloads list the other office's EC PDF", () => {
    const f = {
      ec: { ...ec, download_url: "/api/docs/ec/download/S" },
      ec_offices: { for: WHEN, offices: [office("searched", { download_url: "/api/docs/ec/download/T" }), office("nil", { sro: "X" })] },
    };
    expect(originalDocs(f).map((d) => [d.label, d.url])).toEqual([
      ["Encumbrance certificate (PDF)", "/api/docs/ec/download/S"],
      ["Encumbrance certificate, Tambaram Joint 1 (PDF)", "/api/docs/ec/download/T"],
    ]);
  });
  it("the EC card adds an office column and says the ECs were read together", () => {
    const L = {
      entries: [
        { doc_no: "812/1988", date: "12-03-1988", nature: "Sale Deed", office: "Tambaram Joint 1" },
        { doc_no: "2345/2016", date: "10-05-2016", nature: "Sale Deed", office: "Padappai" },
      ],
      loans: [],
      open_loans: 0,
      offices: ["Padappai", "Tambaram Joint 1"],
    };
    const { container } = render(<EcBody p={{ survey_no: "148" }} ec={ec} L={L} />);
    expect(container.textContent).toContain("read together with the EC from Tambaram Joint 1");
    const head = [...container.querySelectorAll("th")].map((t) => t.textContent);
    expect(head.slice(0, 3)).toEqual(["Doc no", "Office", "Date"]);
    expect(container.textContent).toContain("Tambaram Joint 1");
  });
  it("one office's EC shows no office column", () => {
    const L = { entries: [{ doc_no: "1/2020", date: "01-01-2020", nature: "Sale Deed" }], loans: [], open_loans: 0 };
    const { container } = render(<EcBody p={{ survey_no: "148" }} ec={ec} L={L} />);
    expect([...container.querySelectorAll("th")].map((t) => t.textContent)).not.toContain("Office");
  });
});
