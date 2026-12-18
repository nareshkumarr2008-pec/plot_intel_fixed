import { describe, it, expect } from "vitest";
import { BUYER_SECTIONS, buyerSections, beforeYouPay, finishingSteps, foldedText, stepFor, STEP_TEXT, ALL_RECORD_STEPS, CHECK_TERM } from "./buyerSections.js";
import { resolveChecks } from "./checks.js";
import { checklists } from "./checklists.js";
import { CLEAR, CONFIRM, ADVERSE, NOT_CHECKED } from "./checkStatus.js";
import { GLOSSARY } from "../../tools/glossary.js";
import { STEP_INFO } from "../../docs/chain.js";
import { plot } from "./testFixtures.js";

const NOW = new Date("2026-12-18T10:00:00Z");

describe("BUYER_SECTIONS", () => {
  it("places every registered check in exactly one section", () => {
    const ids = resolveChecks(plot(), {}, NOW).map((c) => c.id);
    const placed = BUYER_SECTIONS.flatMap((s) => s.checks);
    expect(new Set(placed).size).toBe(placed.length);
    for (const id of ids) expect(placed).toContain(id);
  });

  it("names the four buyer questions in order", () => {
    expect(BUYER_SECTIONS.map((s) => s.title)).toEqual(["Ownership", "Loans and court cases", "What you can build", "Location risks"]);
  });
});

describe("buyerSections", () => {
  const checks = [
    { id: "patta", record: "patta", status: NOT_CHECKED },
    { id: "owner_match", record: "patta", status: NOT_CHECKED },
    { id: "classification", record: "areg", status: NOT_CHECKED },
    { id: "waqf", record: "waqf", status: CLEAR },
    { id: "encumbrance", record: "ec", status: ADVERSE },
    { id: "ec_coverage", record: "ec", status: CONFIRM },
    { id: "ecourts", record: "ecourts", status: NOT_CHECKED },
    { id: "water", record: "map", status: CLEAR },
    { id: "something_new", record: "map", status: CLEAR },
    { id: "flood_zone", record: "flood", status: NOT_CHECKED },
  ];

  it("shows Problem and Check rows, offers each missing record once as a card, and folds the rest", () => {
    const [own, loans, , risks] = buyerSections(checks);
    expect(own.rows).toEqual([]);
    expect(own.steps).toEqual(["patta", "areg"]);
    expect(own.folded.map((c) => c.id)).toEqual(["waqf"]);
    expect(loans.rows.map((c) => c.id)).toEqual(["encumbrance", "ec_coverage"]);
    expect(loans.steps).toEqual(["ecourts"]);
    expect(loans.folded).toEqual([]);
    expect(risks.rows).toEqual([]);
    expect(risks.folded.map((c) => c.id)).toEqual(["water", "something_new", "flood_zone"]);
  });

  it("never lists a check twice, and drops only the grey rows a card stands for", () => {
    const shown = buyerSections(checks).flatMap((s) => [...s.rows, ...s.folded].map((c) => c.id));
    expect(new Set(shown).size).toBe(shown.length);
    expect(shown.sort()).toEqual(["ec_coverage", "encumbrance", "flood_zone", "something_new", "waqf", "water"]);
  });

  it("says what is folded in one line", () => {
    const [own, loans, , risks] = buyerSections(checks);
    expect(foldedText(own.folded)).toBe("1 check clear");
    expect(foldedText(risks.folded)).toBe("2 checks clear, 1 not checked");
    expect(foldedText([{ status: NOT_CHECKED }])).toBe("1 not checked");
    expect(foldedText(loans.folded)).toBe("");
  });

  it("asks town plots for the TSLR instead of Patta and A-Register", () => {
    expect(buyerSections(checks, { urban: true })[0].steps).toEqual(["tslr"]);
  });

  it("offers no step for map checks", () => {
    expect(stepFor({ record: "map" })).toBeNull();
    expect(stepFor({ record: "fmb" })).toBe("tngis");
  });
});

describe("beforeYouPay", () => {
  it("lists issue actions first, then key checks not done, without repeats", () => {
    const checks = resolveChecks(plot(), {}, NOW);
    const items = beforeYouPay(checklists(checks), checks);
    expect(items.length).toBeGreaterThan(0);
    expect(new Set(items.map((i) => i.text)).size).toBe(items.length);
  });

  it("puts problems first, then key records not read, then things to confirm", () => {
    const checks = [
      { id: "a", status: CONFIRM, action: "Confirm A" },
      { id: "b", key: true, status: NOT_CHECKED, action: "Get B" },
      { id: "c", status: ADVERSE, action: "Stop C" },
    ];
    const items = beforeYouPay({ issues: [checks[0], checks[2]] }, checks);
    expect(items.map((i) => i.text)).toEqual(["Stop C", "Get B", "Confirm A"]);
  });

  it("stops at the maximum", () => {
    const many = Array.from({ length: 12 }, (_, i) => ({ id: `c${i}`, key: true, status: NOT_CHECKED, action: `Do ${i}` }));
    expect(beforeYouPay({ issues: [] }, many, 5)).toHaveLength(5);
  });
});

describe("finishingSteps", () => {
  it("names the steps for key checks that are not clear, in the order Get all records runs them", () => {
    const checks = [
      { id: "patta", key: true, record: "patta", status: NOT_CHECKED },
      { id: "encumbrance", key: true, record: "ec", status: CONFIRM },
      { id: "waqf", record: "waqf", status: NOT_CHECKED },
      { id: "boundary", key: true, record: "tngis", status: CLEAR },
    ];
    expect(finishingSteps(checks)).toEqual(["ec", "patta"]);
    expect(finishingSteps(checks, true)).toEqual(["ec", "tslr"]);
  });
});

describe("texts", () => {
  it("has a text for every step that can be offered", () => {
    for (const k of [...ALL_RECORD_STEPS, "ecourts"]) expect(STEP_TEXT[k]?.title).toBeTruthy();
    for (const k of ALL_RECORD_STEPS) expect(STEP_INFO[k]).toBeTruthy();
  });

  it("explains checks only with words that are in the glossary", () => {
    const terms = new Set(GLOSSARY.map((g) => g.term));
    for (const t of Object.values(CHECK_TERM)) expect(terms).toContain(t);
  });
});
