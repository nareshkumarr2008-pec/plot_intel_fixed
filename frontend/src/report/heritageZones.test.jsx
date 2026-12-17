// ASI protected monuments and Ramsar wetlands in the report: the two checks and their rows on the zones card.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { BUILTIN_CHECKS as CHECKS } from "./logic/checkDefs.js";
import { HERITAGE_RULES } from "./logic/locationChecks.js";
import { freshness, resolveChecks } from "./logic/checks.js";
import { plot } from "./logic/testFixtures.js";

const NOW = new Date("2026-12-17T10:00:00Z");

afterEach(cleanup);

const zone = (status, extra = {}) => ({
  status,
  inside: [],
  near: [],
  nearest: null,
  near_m: 500,
  look_m: 1000,
  source: "ASI monument numbers from Wikidata (CC0)",
  dataset_date: "2026-12-17",
  approximate: true,
  coverage: { listed: 406, mapped: 263 },
  ...extra,
});
const monument = (distance_m) =>
  zone("near", { near: [{ name: "Shore Temple", kind: "ASI monument N-TN-C1", osm: "", distance_m }] });
const run = (id, Z) => CHECKS.find((c) => c.id === id).resolve({ [id]: Z }, {});

describe("ASI protected monument", () => {
  it("within 100 m is the prohibited area", () => {
    const r = run("asi_monument", monument(60));
    expect(r.status).toBe("adverse");
    expect(r.floor).toBe("MEDIUM");
    expect(r.badge).toBe("Prohibited area");
    expect(r.finding).toBe("Within 100 m of an ASI protected monument: Shore Temple (ASI monument N-TN-C1), 60 m from the plot");
    expect(r.action).toMatch(/^New construction is not allowed within 100 m/);
    expect(r.rule).toBe(HERITAGE_RULES.amasr);
  });
  it("within 300 m is the regulated area and says the distance is to a point", () => {
    const r = run("asi_monument", monument(250));
    expect(r.status).toBe("confirm");
    expect(r.badge).toBe("Regulated area");
    expect(r.action).toContain("National Monuments Authority");
    expect(r.action).toContain("The distance is to the monument's mapped point");
  });
  it("further out is a minor note", () => {
    const r = run("asi_monument", monument(450));
    expect(r.status).toBe("confirm");
    expect(r.severity).toBe("minor");
    expect(r.badge).toBe("Nearby");
  });
  it("clear says how many monuments are mapped", () => {
    expect(run("asi_monument", zone("clear")).finding).toBe(
      "No mapped ASI monument within 500 m (263 of 406 national monuments in Tamil Nadu are on the map)",
    );
  });
  it("without the data it is not checked", () => {
    expect(run("asi_monument", { status: "not_loaded" }).status).toBe("not_checked");
    expect(run("asi_monument", undefined).status).toBe("not_checked");
  });
});

describe("Ramsar wetland", () => {
  const marsh = { name: "Pallikaranai Marsh Reserve Forest", kind: "Ramsar wetland no. 2481", overlap_m2: 1000, pct: 40 };
  it("on the plot says not to pay", () => {
    const r = run("ramsar", zone("inside", { near_m: 100, inside: [marsh], coverage: { listed: 20, mapped: 17 } }));
    expect(r.status).toBe("adverse");
    expect(r.severity).toBe("critical");
    expect(r.floor).toBe("HIGH");
    expect(r.finding).toMatch(/^Ramsar wetland on the plot: Pallikaranai Marsh Reserve Forest, .*\(approximate\)$/);
    expect(r.action).toMatch(/^Do not pay\./);
    expect(r.rule).toBe(HERITAGE_RULES.wetlands);
  });
  it("near the plot names the 50 m rule", () => {
    const r = run("ramsar", zone("near", { near_m: 100, near: [{ ...marsh, distance_m: 40 }] }));
    expect(r.status).toBe("confirm");
    expect(r.action).toContain("within 50 m of the wetland's high flood level");
  });
  it("clear says how many sites are mapped", () => {
    expect(run("ramsar", zone("clear", { near_m: 100, coverage: { listed: 20, mapped: 17 } })).finding).toBe(
      "No mapped Ramsar wetland within 100 m (17 of 20 Ramsar sites in Tamil Nadu are on the map)",
    );
  });
});

describe("report page", () => {
  it("shows both checks on the zones card with their record", () => {
    const P = plot({ asi_monument: monument(60), ramsar: zone("clear", { near_m: 100 }) });
    const { container } = render(<ReportPage parcel={P} facts={{}} now={NOW} />);
    const card = container.querySelector('[data-sec="zones"]');
    expect(card.textContent).toContain("ASI protected monument");
    expect(card.textContent).toContain("Shore Temple");
    expect(card.textContent).toContain("Ramsar wetland");
    expect(card.textContent).toContain("ASI protected monuments and Ramsar wetlands");
    const checks = resolveChecks(P, {}, NOW);
    expect(checks.find((c) => c.id === "asi_monument").record).toBe("heritage");
    expect(freshness(checks).find((r) => r.record === "heritage")).toMatchObject({
      name: "ASI monuments and Ramsar wetlands",
    });
  });
});
