// TNGIS layers in the report: the reserve forest, sanctuary, eco-sensitive zone, HACA and SIPCOT checks, their card,
// the local body on the property card and in the next steps.
import { render, cleanup } from "@testing-library/react";
import ReportPage from "./ReportPage.jsx";
import { BUILTIN_CHECKS as CHECKS } from "./logic/checkDefs.js";
import { localBodyName } from "./logic/offices.js";
import * as L from "./logic.js";
import { plot } from "./logic/testFixtures.js";

const NOW = new Date("2026-12-16T10:00:00Z");

afterEach(cleanup);

const zone = (status, extra = {}) => ({
  status,
  inside: [],
  near: [],
  nearest: null,
  near_m: 0,
  look_m: 0,
  source: "TNGIS (tngis.tn.gov.in)",
  dataset_date: "2025-05-13",
  approximate: false,
  ...extra,
});
const def = (id) => CHECKS.find((c) => c.id === id);
const run = (id, Z) => def(id).resolve({ [id]: Z }, {});

describe("zone checks", () => {
  it("reserve forest on the plot is a critical adverse flag that says not to pay", () => {
    const r = run(
      "reserve_forest",
      zone("inside", {
        near_m: 100,
        inside: [
          {
            name: "Vandalur RF",
            kind: "reserve forest",
            overlap_m2: 400,
            pct: 12,
          },
        ],
      }),
    );
    expect(r.status).toBe("adverse");
    expect(r.severity).toBe("critical");
    expect(r.floor).toBe("HIGH");
    expect(r.finding).toContain(
      "Mapped reserve forest on the plot: Vandalur RF",
    );
    expect(r.finding).not.toContain("approximate");
    expect(r.action).toMatch(
      /^Do not pay\. Reserve forest is government forest land/,
    );
    expect(r.action).toContain("the District Forest Officer");
  });
  it("reserve forest next to the plot asks to fix the boundary", () => {
    const r = run(
      "reserve_forest",
      zone("near", {
        near_m: 100,
        near: [{ name: "Vandalur RF", kind: "reserve forest", distance_m: 40 }],
      }),
    );
    expect(r.status).toBe("confirm");
    expect(r.badge).toBe("Nearby");
    expect(r.action).toContain("fix the forest boundary");
  });
  it("HACA and eco-sensitive zones are on the plot or not", () => {
    const r = run(
      "haca",
      zone("inside", {
        inside: [
          {
            name: "Kotagiri",
            kind: "HACA village",
            overlap_m2: 1000,
            pct: 100,
          },
        ],
      }),
    );
    expect(r.status).toBe("confirm");
    expect(r.action).toContain(
      "Hill Area Conservation Authority (HACA) approval",
    );
    const clear = run("eco_zone", zone("clear"));
    expect(clear.status).toBe("clear");
    expect(clear.finding).toBe("Not in a mapped eco-sensitive zone");
    expect(clear.badge).toBe("Not in one");
  });
  it("SIPCOT clear names the distance it looked at", () => {
    expect(run("sipcot", zone("clear", { near_m: 500 })).finding).toBe(
      "No mapped SIPCOT industrial estate within 500 m",
    );
  });
  it("a server without the layers gives not checked", () => {
    expect(run("sanctuary", { status: "not_loaded" }).status).toBe(
      "not_checked",
    );
    expect(run("sanctuary", undefined).status).toBe("not_checked");
  });
});

describe("local body", () => {
  const p = (local_body) => ({ local_body });
  it("adds the kind of body unless the name already has it", () => {
    expect(
      localBodyName(
        p({ status: "ok", kind: "town_panchayat", name: "Mangadu" }),
      ),
    ).toBe("Mangadu Town Panchayat");
    expect(
      localBodyName(
        p({ status: "ok", kind: "corporation", name: "Avadi Corporation" }),
      ),
    ).toBe("Avadi Corporation");
    expect(localBodyName(p({ status: "not_mapped", kind: "", name: "" }))).toBe(
      "",
    );
    expect(localBodyName({})).toBe("");
  });
  it("names the local body in the approvals step", () => {
    const P = plot({
      local_body: {
        status: "ok",
        kind: "village_panchayat",
        name: "Padappai",
        cumta: true,
      },
    });
    expect(JSON.stringify(L.ruleText(P, {}, L.score(P, {})))).toContain(
      "(planning authority: CMDA or DTCP; local body: Padappai Village Panchayat)",
    );
  });
});

describe("report page", () => {
  it("shows the zones card and the local body with the CUMTA note", () => {
    const P = plot({
      reserve_forest: zone("clear", { near_m: 100 }),
      haca: zone("inside", {
        inside: [
          {
            name: "Kotagiri",
            kind: "HACA village",
            overlap_m2: 1000,
            pct: 100,
          },
        ],
      }),
      local_body: {
        status: "ok",
        kind: "municipality",
        name: "Mangadu",
        ward: "8",
        cumta: true,
      },
    });
    const { container } = render(
      <ReportPage parcel={P} facts={{}} now={NOW} />,
    );
    const card = container.querySelector('[data-sec="zones"]');
    expect(card.textContent).toContain("Protected and regulated areas");
    expect(card.textContent).toContain("Hill Area Conservation Authority area");
    expect(card.textContent).toContain("Kotagiri");
    expect(card.textContent).toContain("map outlines: confirm on site");
    expect(container.textContent).toContain("Mangadu Municipality, ward 8");
    expect(container.textContent).toContain(
      "inside the CUMTA (Chennai metropolitan) area",
    );
  });
});
