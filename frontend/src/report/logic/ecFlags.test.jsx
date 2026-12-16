import { describe, it, expect } from "vitest";
import { render } from "@testing-library/react";
import { parentSubs, parentOnlyEntries, titleDocs } from "./ecMarks.js";
import { resolveChecks, byId, notCovered } from "./checks.js";
import { RULES } from "./checkDefs.js";
import { ruleText } from "./ruleText.js";
import { score } from "./score.js";
import { blockModel } from "./blockModel.js";
import { CLEAR, CONFIRM, NOT_CHECKED, MODERATE } from "./checkStatus.js";
import { RedFlags } from "../page/RedFlags.jsx";
import {
  plot,
  loansNil,
  waterNear,
  powerCross,
  powerCorr,
} from "./testFixtures.js";

const NOW = new Date("2026-12-16T10:00:00Z");
const ec = (extra = {}) => ({
  survey: "148",
  subdiv: "1",
  sro: "Padappai",
  from: "1995-01-01",
  to: "2026-10-31",
  nil: false,
  ...extra,
});
const entry = (doc_no, kind, surveys = []) => ({
  doc_no,
  kind,
  nature: kind,
  surveys,
  refers_to: [],
});
const P = (extra = {}) => plot({ survey_no: "148", subdiv: "1", ...extra });
const C = (p, f) => byId(resolveChecks(p, f, NOW));

describe("ecMarks", () => {
  it("parentSubs mirrors the fetcher", () => {
    expect([
      parentSubs("1A2"),
      parentSubs("1"),
      parentSubs(""),
      parentSubs("-"),
      parentSubs("1/A"),
      parentSubs("2b"),
    ]).toEqual([["1A", "1", ""], [""], [], [], ["1", ""], ["2", ""]]);
  });
  it("entries naming only a parent survey; null when no entry has its surveys read", () => {
    const E = [
      entry("1/1990", "sale", ["148"]),
      entry("2/2010", "sale", ["148/1", "148/2"]),
      entry("3/2012", "sale", ["146/2"]),
      entry("4/2015", "loan"),
    ];
    expect(parentOnlyEntries(E, "148", "1").map((e) => e.doc_no)).toEqual([
      "1/1990",
    ]);
    expect(parentOnlyEntries(E, "148", "1A").map((e) => e.doc_no)).toEqual([
      "1/1990",
      "2/2010",
    ]);
    expect(parentOnlyEntries([entry("4/2015", "loan")], "148", "1")).toBeNull();
  });
  it("title deeds are the transfers, newest first", () => {
    expect(
      titleDocs([
        entry("1/1990", "sale"),
        entry("2/2000", "loan"),
        entry("3/2005", "gift"),
        entry("4/2010", "partition"),
      ]).map((e) => e.doc_no),
    ).toEqual(["4/2010", "3/2005", "1/1990"]);
  });
});

describe("Section 47-A remark in the EC", () => {
  it("a remark is a point to confirm naming the document", () => {
    const c = C(P(), {
      ec: ec(),
      loans: {
        ...loansNil,
        stamp_47a: [{ doc_no: "120/1992", text: "u/s 47-A" }],
      },
    }).stamp_47a;
    expect(c).toMatchObject({
      status: CONFIRM,
      severity: MODERATE,
      badge: "47-A",
    });
    expect(c.finding).toBe(
      "The EC notes Section 47-A (stamp duty undervaluation) against document 120/1992",
    );
  });
  it("no remark is clear; an EC read before this check is not checked; no EC is not checked", () => {
    expect(
      C(P(), { ec: ec(), loans: { ...loansNil, stamp_47a: [] } }).stamp_47a
        .status,
    ).toBe(CLEAR);
    expect(C(P(), { ec: ec(), loans: loansNil }).stamp_47a.status).toBe(
      NOT_CHECKED,
    );
    expect(C(P(), {}).stamp_47a.status).toBe(NOT_CHECKED);
    expect(
      C(P(), { ec: ec({ nil: true }), loans: loansNil }).stamp_47a.status,
    ).toBe(CLEAR);
  });
  it("the 47-A proceedings line stays in Not covered: the EC remark is not the Collector's file", () => {
    const checks = resolveChecks(
      P(),
      { ec: ec(), loans: { ...loansNil, stamp_47a: [] } },
      NOW,
    );
    expect(notCovered(checks).map((n) => n.coveredBy)).toContain("s47a");
  });
});

describe("EC entries naming only the parent survey", () => {
  const f = (entries) => ({ ec: ec(), loans: { ...loansNil, entries } });
  it("flags deeds that recite only the undivided survey", () => {
    const c = C(
      P(),
      f([
        entry("120/1990", "sale", ["148"]),
        entry("1234/2015", "sale", ["148/1"]),
      ]),
    ).parent_only;
    expect(c).toMatchObject({
      status: CONFIRM,
      severity: MODERATE,
      badge: "Parent only",
    });
    expect(c.finding).toBe(
      "1 EC entry names only the undivided survey (120/1990)",
    );
  });
  it("clear when every entry names the sub-division; not checked when no survey numbers were read", () => {
    expect(
      C(P(), f([entry("1234/2015", "sale", ["148/1"])])).parent_only.status,
    ).toBe(CLEAR);
    expect(C(P(), f([entry("1234/2015", "sale")])).parent_only.status).toBe(
      NOT_CHECKED,
    );
  });
  it("a survey without a sub-division has nothing to check", () => {
    expect(
      C(P({ subdiv: "" }), { ec: ec({ subdiv: "" }), loans: loansNil })
        .parent_only,
    ).toMatchObject({ status: CLEAR, badge: "No sub-division" });
  });
});

describe("wet (nanjai) land", () => {
  const patta = (type) => ({
    when: "2026-12-01",
    fields: type == null ? {} : { "Land type": type },
    rows: [],
  });
  it("nanjai is a point to confirm with the change of land use rule next to it", () => {
    for (const t of ["Nanjai", "நன்செய்", "Wet"]) {
      const c = C(P(), { patta: patta(t) }).wet_land;
      expect(c).toMatchObject({
        status: CONFIRM,
        severity: MODERATE,
        badge: "Wet land",
        rule: RULES.wetLand,
      });
    }
  });
  it("punjai is clear; no land type or no patta is not checked", () => {
    expect(C(P(), { patta: patta("Punjai") }).wet_land.status).toBe(CLEAR);
    expect(C(P(), { patta: patta(null) }).wet_land.status).toBe(NOT_CHECKED);
    expect(C(P(), {}).wet_land.status).toBe(NOT_CHECKED);
  });
});

describe("rules next to findings", () => {
  it("a water body within 15 m carries TNCDBR rule 27(1); one 40 m away does not", () => {
    const near = (m) => ({
      ...waterNear,
      near: [{ kind: "canal", distance_m: m }],
    });
    expect(C(P({ water: near(10) }), {}).water.rule).toBe(RULES.water15);
    expect(C(P({ water: near(40) }), {}).water.rule).toBe("");
  });
  it("an HT line over or near the plot carries CEA regulation 61", () => {
    expect(C(P({ power: powerCross }), {}).ht_line.rule).toBe(RULES.htLine);
    expect(C(P({ power: powerCorr }), {}).ht_line.rule).toBe(RULES.htLine);
    expect(C(P({ power: { status: "clear" } }), {}).ht_line.rule).toBe("");
  });
  it("red flags print the rule under what to do", () => {
    const checks = resolveChecks(P({ power: powerCross }), {}, NOW).filter(
      (c) => c.severity,
    );
    const { container } = render(<RedFlags flags={checks} />);
    const flag = [...container.querySelectorAll(".flag")].find((x) =>
      x.textContent.includes("HT power line"),
    );
    expect(flag.querySelector("p.rule").textContent).toBe(
      "Rule " + RULES.htLine,
    );
  });
});

describe("next steps from the EC", () => {
  it("lists the title deeds to collect and asks for a fresh EC at registration", () => {
    const p = P();
    const f = {
      ec: ec(),
      loans: {
        ...loansNil,
        entries: [
          entry("120/1990", "sale"),
          entry("200/2005", "loan"),
          entry("1234/2015", "gift"),
        ],
      },
    };
    const steps = ruleText(p, f, score(p, f)).next_steps;
    expect(steps).toContain(
      "Collect from the seller the original title deeds the EC lists: 1234/2015 (gift), 120/1990 (sale).",
    );
    expect(steps).toContain(
      "Just before registration, get a fresh EC up to the month of registration, to catch anything registered after 31 Oct 2026.",
    );
  });
  it("a flagged EC remark is also a point to confirm", () => {
    const p = P();
    const f = {
      ec: ec(),
      loans: { ...loansNil, stamp_47a: [{ doc_no: "120/1992", text: "" }] },
    };
    expect(
      ruleText(p, f, score(p, f)).to_confirm.map((t) => t.title),
    ).toContain(
      "The EC notes Section 47-A (stamp duty undervaluation) against document 120/1992",
    );
  });
});

describe("in a report on several surveys", () => {
  it("a joint EC's 47-A check appears once; entries naming only the parent stay per survey", () => {
    const sq = (x0) => ({
      type: "Polygon",
      coordinates: [
        [
          [x0, 12.9],
          [x0 + 0.001, 12.9],
          [x0 + 0.001, 12.901],
          [x0, 12.901],
          [x0, 12.9],
        ],
      ],
    });
    const loans = {
      ...loansNil,
      stamp_47a: [],
      entries: [entry("120/1990", "sale", ["148"])],
    };
    const joint = { joint: ["148/1", "148/2"], joint_id: "S1" };
    const m = blockModel(
      [
        {
          parcel: P({ id: 1, geometry: sq(80) }),
          facts: { ec: ec(joint), loans },
        },
        {
          parcel: P({ id: 2, subdiv: "2", geometry: sq(80.001) }),
          facts: { ec: ec({ ...joint, subdiv: "2" }), loans },
        },
      ],
      NOW,
    );
    expect(m.checks.filter((c) => c.base === "stamp_47a")).toHaveLength(1);
    expect(
      m.checks.filter((c) => c.base === "parent_only").map((c) => c.status),
    ).toEqual([CONFIRM, CONFIRM]);
  });
});
