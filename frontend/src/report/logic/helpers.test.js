// Parity of the small helpers (legacy/report.js vs src/report/logic.js).
import * as L from "../logic.js";
import { LG } from "./testSupport.js";

describe("small helpers", () => {
  it("RESTRICTED / NEAR_ORDER / TRANSFER", () => {
    expect(L.RESTRICTED).toEqual(LG.RESTRICTED);
    expect(L.NEAR_ORDER).toEqual(LG.NEAR_ORDER);
    expect(L.TRANSFER.source).toBe(LG.TRANSFER.source);
    expect(L.TRANSFER.flags).toBe(LG.TRANSFER.flags);
  });
  it("restrictedLabels", () => {
    for (const A of [undefined, {}, { flags: ["temple", "private"], labels: ["T", "P"] }, { flags: ["road", "burial", "x"], labels: ["R", "B", "X"] }])
      expect(L.restrictedLabels(A)).toEqual(LG.restrictedLabels(A));
  });
  it("years / dmy", () => {
    const pairs = [["1994-01-01", "2024-06-30"], ["2024-01-01", "2023-01-01"], [null, "2024-01-01"], ["2014-01-01", "2024-01-01"], ["x", "y"]];
    for (const [a, b] of pairs) expect(L.years(a, b)).toBe(LG.years(a, b));
    for (const d of ["2024-06-30", "", null, undefined, "garbage", "2020-02-29T10:00:00Z", "30/06/2024"]) expect(L.dmy(d)).toBe(LG.dmy(d));
  });
  it("kmTxt", () => {
    for (const k of [0, 0.05, 0.4, 0.999, 1, 1.25, 12.34, "2.5"]) expect(L.kmTxt(k)).toBe(LG.kmTxt(k));
  });
  it("FAC_RANK", () => {
    for (const k of ["School", "Higher Secondary School", "College", "Medical College", "Universities", "Hospital", "Hospitals", "District Hospital", "Primary Health Centre", "Health Sub Centre", "Police Station", "College Hospital", " Hospital "])
      expect(L.FAC_RANK(k)).toBe(LG.FAC_RANK(k));
  });
  it("gvParse", () => {
    const txts = [
      "Rs. 1,250 per sq.ft. residential", "Rs.1,500/sq.ft", "₹ 16146 / sq.m", "Rs 2,00,000 per acre", "5000 per cent", "1200 per sq. feet", "300 per square metre",
      "75000 per hectare", "250 per are", "Rs 90 / sqft", "100 per sq.mt", "no rate here", "", null, undefined, "1.5 lakh per furlong",
    ];
    for (const t of txts) expect(L.gvParse(t)).toEqual(LG.gvParse(t));
  });
  it("nameKey / namesMatch", () => {
    const names = ["Thiru. Anbu S/o Raman", "Mrs. Lakshmi W/o Gopal", "M. Selvam", "  ", "", null, "முருகன் செல்வம்", "Smt Kala", "A B", "Daughter of Ravi Kumar"];
    for (const a of names) {
      expect(L.nameKey(a)).toBe(LG.nameKey(a));
      for (const b of names) expect(L.namesMatch(a, b)).toBe(LG.namesMatch(a, b));
    }
  });
});
