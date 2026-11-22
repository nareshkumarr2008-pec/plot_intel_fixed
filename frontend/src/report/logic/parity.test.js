// Parity: legacy/report.js (run in a Node vm) vs src/report/logic.js on realistic fixtures.
import * as L from "../logic.js";
import { LG } from "./testSupport.js";
import { fixtures } from "./testFixtures.js";

describe("legacy vs ported: parity on fixtures", () => {
  for (const [name, [p, f]] of Object.entries(fixtures)) {
    describe(name, () => {
      const sc = LG.score(p, f);
      it("score", () => expect(L.score(p, f)).toEqual(sc));
      it("ruleText", () => expect(L.ruleText(p, f, sc)).toEqual(LG.ruleText(p, f, sc)));
      it("factsForAI", () => expect(L.factsForAI(p, f, sc)).toEqual(LG.factsForAI(p, f, sc)));
      it("ownership", () => expect(L.ownership(f)).toEqual(LG.ownership(f)));
      it("gvFacts", () => expect(L.gvFacts(f)).toEqual(LG.gvFacts(f)));
      it("summaryRequest = legacy POST body", () =>
        expect(JSON.parse(JSON.stringify(L.summaryRequest(p, f, sc)))).toEqual(
          JSON.parse(JSON.stringify({ facts: LG.factsForAI(p, f, sc) })),
        ));
    });
  }
});
