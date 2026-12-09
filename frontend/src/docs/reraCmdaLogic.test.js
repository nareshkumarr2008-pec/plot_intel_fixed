import { describe, it, expect } from "vitest";
import {
  cleanPlace,
  defaultQuery,
  extractCmdaRefs,
  filterRecords,
  parcelChips,
  reraCmdaFact,
  safeRegistryUrl,
  toCSV,
} from "./reraCmdaLogic.js";
import { cmdaTile, reraTile } from "./tiles.js";

const rows = [
  {
    authority: "CMDA",
    number: "CMDA/PP/LAYOUT-1/0012/2025",
    permit: "OL-01737",
    kind: "Layout",
    year: "2025",
    title: "Layout",
    details: "",
  },
  {
    authority: "RERA",
    number: "TN/01/Building/0001/2024",
    kind: "Building",
    year: "2024",
    title: "Green Garden",
    promoter: "Example Promoter",
    details: "Chennai, Tamil Nadu",
  },
];

describe("reraCmdaLogic (ported from land-record-checker)", () => {
  it("matches identifiers across spaces and punctuation without mixing registries", () => {
    expect(filterRecords(rows, { authority: "CMDA", query: "OL 01737" })).toHaveLength(1);
    expect(filterRecords(rows, { authority: "RERA", query: "OL 01737" })).toHaveLength(0);
  });

  it("combines names, locations and year/kind filters", () => {
    expect(filterRecords(rows, { authority: "RERA", query: "garden chennai", year: "2024", kind: "Building" })).toHaveLength(1);
    expect(filterRecords(rows, { authority: "RERA", query: "garden", year: "2025" })).toHaveLength(0);
  });

  it("keeps no match empty without fabricating approval", () => {
    expect(filterRecords(rows, { authority: "CMDA", query: "not-a-real-number" })).toEqual([]);
  });

  it("escapes embedded quotes and neutralises spreadsheet formulas in CSV", () => {
    const csv = toCSV([{ title: '=HYPERLINK("evil")', number: "a,b" }]);
    expect(csv).toContain('"\'=HYPERLINK(""evil"")"');
    expect(csv).toContain('"a,b"');
  });

  it("allows only official CMDA and TNRERA document URLs", () => {
    expect(safeRegistryUrl("https://rera.tn.gov.in/formcqr/abc")).toBe("https://rera.tn.gov.in/formcqr/abc");
    expect(safeRegistryUrl("https://www.cmdachennai.gov.in/pdfs/plan.pdf")).toBe(
      "https://www.cmdachennai.gov.in/pdfs/plan.pdf",
    );
    expect(safeRegistryUrl("javascript:alert(1)")).toBeNull();
    expect(safeRegistryUrl("https://evil.example/file.pdf")).toBeNull();
  });

  it("cleans directional suffixes, builds parcel chips and extracts CMDA refs", () => {
    expect(cleanPlace("Venjamangudalur(West)")).toBe("Venjamangudalur");
    expect(defaultQuery("RERA", { village: "Venjamangudalur(West)" })).toBe("Venjamangudalur");
    expect(defaultQuery("CMDA", { village: "Venjamangudalur(West)" })).toBe("");
    const chips = parcelChips("RERA", { village: "Singanallur", district: "Coimbatore", survey_no: "472" }, {});
    expect(chips.map((c) => c.query)).toEqual(["Singanallur", "Singanallur 472", "Coimbatore"]);
    expect(
      extractCmdaRefs({ rera: { selected: { approval: "Permission CMDA/PP/NHRB/C/0650/2024 permit OL-01520" } } }),
    ).toEqual(["CMDA/PP/NHRB/C/0650/2024", "OL-01520"]);
  });

  it("computes RERA and CMDA record tile tones", () => {
    expect(reraTile({})).toEqual({ tone: "", text: "RERA (TNRERA)" });
    expect(cmdaTile({})).toEqual({ tone: "", text: "CMDA approvals" });
    expect(reraTile({ rera: reraCmdaFact("RERA", { total: 2 }) })).toEqual({ tone: "warn", text: "RERA: 2 matches" });
    expect(reraTile({ rera: reraCmdaFact("RERA", { selected: { number: "TN/1" } }) })).toEqual({
      tone: "good",
      text: "RERA matched",
    });
    expect(cmdaTile({ cmda: reraCmdaFact("CMDA", { total: 0 }) })).toEqual({ tone: "warn", text: "CMDA: no match" });
  });
});
