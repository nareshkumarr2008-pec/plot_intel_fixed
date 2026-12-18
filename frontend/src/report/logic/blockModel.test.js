import { describe, it, expect } from "vitest";
import { blockModel, blockTitle, blockSummaryRequest, sameOwner, andList, ecShares } from "./blockModel.js";
import { touches, blockLayout } from "./blockLayout.js";
import { ADVERSE, CONFIRM, CLEAR, NOT_CHECKED } from "./checkStatus.js";
import { VERDICTS } from "./verdict.js";
import { notCovered } from "./checks.js";
import { ecOpen, loansOpen, loansNil, rwClear, rwNotified } from "./testFixtures.js";

const NOW = new Date("2026-12-16T10:00:00Z");
// 0.001 degree squares side by side at latitude 12.9 (about 108 m), and one far away
const sq = (x0) => ({
  type: "Polygon",
  coordinates: [[[x0, 12.9], [x0 + 0.001, 12.9], [x0 + 0.001, 12.901], [x0, 12.901], [x0, 12.9]]],
});
const plot = (id, sub, x0, extra = {}) => ({
  id,
  survey_no: "148",
  subdiv: sub,
  village: "Padappai",
  taluk: "Kundrathur",
  district: "Kancheepuram",
  lgd: 1,
  area_sqm: 1000,
  centroid: [12.9005, x0 + 0.0005],
  geometry: sq(x0),
  road_widening: rwClear,
  ...extra,
});
const patta = (owner) => ({ source: "tngis", when: "2026-12-01T00:00:00Z", fields: { "Owner(s)": owner, "Land type": "Punjai" }, rows: [] });
const ec = (survey) => ({ ...ecOpen, survey, from: "1990-01-01", to: "2026-10-31" });

const A = () => plot(1, "1", 80.0);
const B = () => plot(2, "2", 80.001);
const far = () => plot(3, "3", 80.01);

describe("blockLayout", () => {
  it("plots sharing an edge touch; plots apart do not", () => {
    expect(touches(A(), B())).toBe(true);
    expect(touches(A(), far())).toBe(false);
  });
  it("a gap of about 1 m still counts as shared, 20 m does not", () => {
    expect(touches(A(), plot(4, "4", 80.00101))).toBe(true);
    expect(touches(A(), plot(5, "5", 80.0012))).toBe(false);
  });
  it("lists the plots not joined to the first, through touching plots", () => {
    const L = blockLayout([A(), B(), plot(6, "6", 80.002), far()]);
    expect(L.apart.map((p) => p.id)).toEqual([3]);
    expect(L.villages).toEqual(["Padappai"]);
  });
  it("a plot without an outline makes the layout unchecked", () => {
    expect(blockLayout([A(), { ...B(), geometry: null }])).toMatchObject({ mapped: false, apart: [] });
  });
});

describe("sameOwner", () => {
  it("is strict: a shared word alone is not the same owner", () => {
    expect(sameOwner("Rajesh Kumar S", "Rajesh Kumar")).toBe(true);
    expect(sameOwner("Thiru Venkatesan", "venkatesan")).toBe(true);
    expect(sameOwner("Rajesh Kumar", "Suresh Kumar")).toBe(false);
    expect(sameOwner("", "Kumar")).toBe(false);
  });
});

describe("blockModel", () => {
  it("two owners on two adjoining surveys: a point to confirm, and the verdict asks to resolve it", () => {
    const m = blockModel(
      [
        { parcel: A(), facts: { patta: patta("Rajesh Kumar S"), ec: ec("148/1"), loans: loansNil } },
        { parcel: B(), facts: { patta: patta("Venkatesan R"), ec: ec("148/2"), loans: loansNil } },
      ],
      NOW,
    );
    const own = Object.fromEntries(m.own.map((c) => [c.id, c]));
    expect(own.block_owners).toMatchObject({ status: CONFIRM, badge: "2 owners" });
    expect(own.block_owners.finding).toContain("S.No. 148/1 Rajesh Kumar S");
    expect(own.block_owners.factFinding).not.toMatch(/Rajesh|Venkatesan/);
    expect(own.block_layout.status).toBe(CLEAR);
    expect(m.sc.verdict.id).toBe(VERDICTS.resolve.id);
    expect(m.lists.issues.map((c) => c.id)).toContain("block_owners");
    expect(blockTitle(m)).toBe("Surveys 148/1 and 148/2, Padappai");
  });

  it("one owner on every patta is clear", () => {
    const m = blockModel(
      [
        { parcel: A(), facts: { patta: patta("Rajesh Kumar S") } },
        { parcel: B(), facts: { patta: patta("RAJESH KUMAR") } },
      ],
      NOW,
    );
    expect(m.own[0]).toMatchObject({ id: "block_owners", status: CLEAR });
  });

  it("without every patta the owners are not checked", () => {
    const m = blockModel([{ parcel: A(), facts: { patta: patta("X Y") } }, { parcel: B(), facts: {} }], NOW);
    expect(m.own[0]).toMatchObject({ status: NOT_CHECKED });
    expect(m.own[0].finding).toContain("S.No. 148/2");
  });

  it("a survey that touches no other is flagged", () => {
    const m = blockModel([{ parcel: A(), facts: {} }, { parcel: far(), facts: {} }], NOW);
    expect(m.own[1]).toMatchObject({ id: "block_layout", status: CONFIRM });
    expect(m.own[1].finding).toMatch(/^S\.No\. 148\/3 does not touch/);
  });

  it("record checks stay per survey with unique ids; site checks appear once, from the worst survey", () => {
    const m = blockModel(
      [
        { parcel: A(), facts: {} },
        { parcel: B({}), facts: {} },
        { parcel: plot(7, "7", 80.002, { road_widening: rwNotified }), facts: {} },
      ],
      NOW,
    );
    const ids = m.checks.map((c) => c.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.filter((id) => id.startsWith("patta@"))).toHaveLength(3);
    expect(ids.filter((id) => id === "road")).toHaveLength(1);
    expect(m.site.road).toMatchObject({ status: ADVERSE, survey: "148/7", from: 2 });
    expect(m.site.road.finding).toMatch(/^S\.No\. 148\/7: /);
    expect(m.site.road.bySurvey.map((x) => x.c.status)).toEqual([CLEAR, CLEAR, ADVERSE]);
    expect(m.sc.level).toBe("HIGH");
    expect(m.sc.verdict.id).toBe(VERDICTS.stop.id);
  });

  it("each score part takes the survey with the most points", () => {
    const m = blockModel(
      [
        { parcel: A(), facts: { ec: ec("148/1"), loans: loansOpen } },
        { parcel: B(), facts: {} },
      ],
      NOW,
    );
    const enc = m.sc.cats.find((c) => c.name === "Encumbrance");
    expect(enc.pts).toBe(25);
    expect(enc.note).toMatch(/^S\.No\. 148\/1: 2 open loans/);
    const cov = m.sc.cats.find((c) => c.name === "EC coverage");
    expect(cov.note).toMatch(/^S\.No\. 148\/2: no EC/);
    expect(m.sc.total).toBe(m.sc.cats.reduce((a, c) => a + c.pts, 0));
    expect(enc.done).toBe(false);
  });

  it("the not-covered list reads the renamed checks by their registered id", () => {
    const m = blockModel([{ parcel: A(), facts: { ecourts: undefined } }, { parcel: B(), facts: {} }], NOW);
    expect(notCovered(m.checks).map((n) => n.coveredBy)).toContain("ecourts");
  });

  it("next steps that every survey needs appear once, for each survey", () => {
    const m = blockModel([{ parcel: A(), facts: {} }, { parcel: B(), facts: {} }], NOW);
    expect(m.rules.next_steps).toContain("Check the Tamil Nadu Waqf Board lands list for each survey.");
    expect(m.rules.next_steps.filter((s) => s.includes("Waqf"))).toHaveLength(1);
    expect(m.rules.summary).toMatch(/^This report covers 2 surveys in Padappai village: S\.No\. 148\/1 and S\.No\. 148\/2/);
  });

  it("the summary request carries no owner names", () => {
    const m = blockModel(
      [
        { parcel: A(), facts: { patta: patta("Rajesh Kumar S") } },
        { parcel: B(), facts: { patta: patta("Venkatesan R") } },
      ],
      NOW,
    );
    const body = JSON.stringify(blockSummaryRequest(m));
    expect(body).not.toMatch(/Rajesh|Venkatesan/);
    expect(blockSummaryRequest(m).facts.surveys.map((s) => s.survey)).toEqual(["148/1", "148/2"]);
  });

  it("keeps the last result for the same group and time", () => {
    const g = [{ parcel: A(), facts: {} }, { parcel: B(), facts: {} }];
    expect(blockModel(g, NOW)).toBe(blockModel(g, NOW));
  });
});

describe("joint EC in the block", () => {
  const joint = (survey, sub) => ({ ...ec(survey), subdiv: sub, joint: ["148/1", "148/2"], joint_id: "S1" });
  const g = () => [
    { parcel: A(), facts: { ec: { ...joint("148", "1") }, loans: loansOpen } },
    { parcel: B(), facts: { ec: { ...joint("148", "2") }, loans: loansOpen } },
    { parcel: far(), facts: { ec: ec("148/3"), loans: loansNil } },
  ];

  it("the EC checks of a joint EC appear once, naming every survey it covers", () => {
    const m = blockModel(g(), NOW);
    expect(m.shares.map((x) => x && x.lead)).toEqual([0, 0, null]);
    const enc = m.checks.filter((c) => c.base === "encumbrance");
    expect(enc.map((c) => c.id)).toEqual(["encumbrance@0", "encumbrance@2"]);
    expect(enc[0]).toMatchObject({ label: "Loans and charges (EC), S.No. 148/1 and 148/2", shared: ["148/1", "148/2"], status: ADVERSE });
    expect(enc[0].finding).toMatch(/^S\.No\. 148\/1 and 148\/2 \(one EC\): /);
    expect(m.checks.filter((c) => c.base === "ec_coverage")).toHaveLength(2);
    expect(m.checks.filter((c) => c.base === "patta")).toHaveLength(3);
  });

  it("an open loan of the joint EC is one point to confirm, not one per survey", () => {
    const m = blockModel(g(), NOW);
    const loans = m.rules.to_confirm.filter((t) => /^S\.No\. [^:]+: Loan /.test(t.title));
    expect(loans.map((t) => t.title.split(":")[0])).toEqual(["S.No. 148/1 and 148/2", "S.No. 148/1 and 148/2"]);
    expect(blockSummaryRequest(m).facts.surveys[1].ec_is_one_joint_ec_for_surveys).toEqual(["148/1", "148/2"]);
  });

  it("surveys with their own ECs share nothing", () => {
    expect(ecShares([{ f: { ec: { joint_id: "a" } } }, { f: { ec: {} } }, { f: {} }])).toEqual([null, null, null]);
  });
});

describe("andList", () => {
  it("joins with commas and a final and", () => {
    expect([andList(["a"]), andList(["a", "b"]), andList(["a", "b", "c"])]).toEqual(["a", "a and b", "a, b and c"]);
  });
});
