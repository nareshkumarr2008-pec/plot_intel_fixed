import { describe, it, expect } from "vitest";
import { parseHash, reportHash } from "./route.js";

describe("parseHash", () => {
  it.each([
    ["", { page: "home" }],
    ["#map", { page: "map" }],
    ["#sample", { page: "sample" }],
    ["#report/629418/148", { page: "report", village: "629418", survey: "148" }],
    ["#report/629418/148%2F2", { page: "report", village: "629418", survey: "148/2" }],
    ["#report/629418/148/2", { page: "report", village: "629418", survey: "148/2" }],
    ["#report/629418/", { page: "home" }],
    ["#report/", { page: "home" }],
    ["#elsewhere", { page: "home" }],
  ])("%s", (hash, route) => {
    expect(parseHash(hash)).toEqual(route);
  });

  it("round-trips a report hash", () => {
    expect(parseHash(reportHash("629418", " 148/2A "))).toEqual({ page: "report", village: "629418", survey: "148/2A" });
  });
});
