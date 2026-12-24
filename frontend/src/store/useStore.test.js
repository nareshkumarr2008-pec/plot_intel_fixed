import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { CACHE_MAX, GROUP_MAX, useStore } from "./useStore.js";

const KEY = "pc_saved_records_v1";
const plot = (n) => ({ id: n, district: "D", taluk: "T", village: "V", survey_no: String(n) });
const saved = () => JSON.parse(localStorage.getItem(KEY) || "{}");

describe("saved records", () => {
  beforeEach(() => {
    localStorage.clear();
    useStore.setState({ facts: {}, parcel: null, dialog: null, chain: null });
  });
  afterEach(() => vi.restoreAllMocks());

  it("keeps only the record facts, and a selected plot gets them back", () => {
    useStore.getState().setFact(plot(1), { ec: { a: 1 }, guideline: { b: 2 } });
    expect(saved()["d|t|v|1"].facts).toEqual({ ec: { a: 1 } });
    useStore.setState({ facts: {} });
    useStore.getState().selectParcel(plot(1), 0, 0);
    expect(useStore.getState().getFacts(plot(1)).ec).toEqual({ a: 1 });
  });

  it("a plot with nothing saved adds no entry to the in-memory facts", () => {
    useStore.getState().selectParcel(plot(2), 0, 0);
    expect(useStore.getState().facts).toEqual({});
  });

  it("drops records older than 30 days", () => {
    localStorage.setItem(KEY, JSON.stringify({ "d|t|v|3": { saved: Date.now() - 31 * 864e5, facts: { ec: {} } } }));
    useStore.getState().selectParcel(plot(3), 0, 0);
    expect(useStore.getState().getFacts(plot(3)).ec).toBeUndefined();
    useStore.getState().setFact(plot(4), "ec", {});
    expect(Object.keys(saved())).toEqual(["d|t|v|4"]);
  });

  it("is bounded to CACHE_MAX entries, newest first", () => {
    const now = Date.now();
    const many = Object.fromEntries(
      Array.from({ length: CACHE_MAX + 20 }, (_, i) => [`k${i}`, { saved: now - i * 1000, facts: { ec: {} } }]),
    );
    localStorage.setItem(KEY, JSON.stringify(many));
    useStore.getState().setFact(plot(5), "ec", {});
    const keys = Object.keys(saved());
    expect(keys).toHaveLength(CACHE_MAX);
    expect(keys[0]).toBe("d|t|v|5");
    expect(keys).not.toContain(`k${CACHE_MAX + 19}`);
  });

  it("when storage is full, drops the oldest entries so the new record is still saved", () => {
    const now = Date.now();
    const old = Object.fromEntries(Array.from({ length: 40 }, (_, i) => [`k${i}`, { saved: now - (i + 1) * 1000, facts: { ec: {} } }]));
    localStorage.setItem(KEY, JSON.stringify(old));
    const real = Storage.prototype.setItem;
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (k, v) {
      if (v.length > 600) throw new DOMException("full", "QuotaExceededError");
      return real.call(this, k, v);
    });
    useStore.getState().setFact(plot(6), "ec", { x: 1 });
    const c = saved();
    expect(c["d|t|v|6"].facts.ec).toEqual({ x: 1 });
    expect(Object.keys(c).length).toBeLessThan(41);
  });
});

describe("saved records per sub-division", () => {
  const sub = (id, subdiv) => ({ id, district: "D", taluk: "T", village: "V", survey_no: "148", subdiv });
  beforeEach(() => {
    localStorage.clear();
    useStore.setState({ facts: {}, parcel: null, group: [], adding: false });
  });

  it("148/1 and 148/2 keep their own records", () => {
    useStore.getState().setFact(sub(1, "1"), "ec", { who: "148/1" });
    useStore.getState().setFact(sub(2, "2"), "ec", { who: "148/2" });
    expect(Object.keys(saved()).sort()).toEqual(["d|t|v|148|1", "d|t|v|148|2"]);
    useStore.setState({ facts: {} });
    useStore.getState().selectParcel(sub(2, "2"), 0, 0);
    expect(useStore.getState().getFacts(sub(2, "2")).ec).toEqual({ who: "148/2" });
  });

  it("persists an explicit All selection so map sub-divisions do not return after reload", () => {
    const p = sub(3, "1");
    useStore.getState().setFact(p, { subdiv_choice: "All", ec: { parent: true } });
    useStore.setState({ facts: {} });

    useStore.getState().selectParcel(p, 0, 0);

    expect(useStore.getState().getFacts(p).subdiv_choice).toBe("All");
  });

  it("an entry saved under the old key is used only by the sub-division its records name", () => {
    localStorage.setItem(KEY, JSON.stringify({ "d|t|v|148": { saved: Date.now(), facts: { ec: { subdiv: "1" } } } }));
    useStore.getState().selectParcel(sub(2, "2"), 0, 0);
    expect(useStore.getState().getFacts(sub(2, "2")).ec).toBeUndefined();
    useStore.getState().selectParcel(sub(1, "1"), 0, 0);
    expect(useStore.getState().getFacts(sub(1, "1")).ec).toEqual({ subdiv: "1" });
  });

  it("an old entry without a sub-division in its records is not given to a sub-divided plot", () => {
    localStorage.setItem(KEY, JSON.stringify({ "d|t|v|148": { saved: Date.now(), facts: { ec: {} } } }));
    useStore.getState().selectParcel(sub(1, "1"), 0, 0);
    expect(useStore.getState().getFacts(sub(1, "1")).ec).toBeUndefined();
  });

  it("forgetting a plot also drops its old-key entry", () => {
    localStorage.setItem(KEY, JSON.stringify({ "d|t|v|148": { saved: Date.now(), facts: { subdiv_used: "1", ec: {} } } }));
    useStore.getState().setFact(sub(1, "1"), "patta", { x: 1 });
    useStore.getState().forgetFacts(sub(1, "1"));
    expect(saved()).toEqual({});
  });
});

describe("survey group", () => {
  const P = (id) => ({ id, district: "D", taluk: "T", village: "V", survey_no: String(id), centroid: [12.9, 80.1] });
  beforeEach(() => {
    localStorage.clear();
    useStore.setState({ facts: {}, parcel: null, pin: null, group: [], adding: false, status: "" });
  });

  it("adding starts from the selected plot; clicked plots join and are shown; a second click takes one out", () => {
    const s = useStore.getState;
    s().selectParcel(P(1), 0, 0);
    s().startAdding();
    expect(s().group.map((q) => q.id)).toEqual([1]);
    s().toggleInGroup(P(2), 5, 6);
    expect(s().group.map((q) => q.id)).toEqual([1, 2]);
    expect(s().parcel.id).toBe(2);
    expect(s().pin).toEqual({ lng: 5, lat: 6 });
    s().toggleInGroup(P(2));
    expect(s().group.map((q) => q.id)).toEqual([1]);
    expect(s().parcel.id).toBe(1);
    expect(s().pin).toEqual({ lat: 12.9, lng: 80.1 });
    s().toggleInGroup(P(1));
    expect(s().group.map((q) => q.id)).toEqual([1]);
  });

  it("a joined plot gets its saved records", () => {
    useStore.getState().setFact(P(3), "ec", { a: 1 });
    useStore.setState({ facts: {} });
    useStore.getState().selectParcel(P(1), 0, 0);
    useStore.getState().startAdding();
    useStore.getState().toggleInGroup(P(3), 0, 0);
    expect(useStore.getState().getFacts(P(3)).ec).toEqual({ a: 1 });
  });

  it("holds at most GROUP_MAX surveys", () => {
    useStore.getState().selectParcel(P(1), 0, 0);
    useStore.getState().startAdding();
    for (let i = 2; i <= GROUP_MAX + 2; i++) useStore.getState().toggleInGroup(P(i), 0, 0);
    expect(useStore.getState().group).toHaveLength(GROUP_MAX);
    expect(useStore.getState().status).toBe(`One report can cover up to ${GROUP_MAX} surveys.`);
  });

  it("done adding with one survey goes back to a one-survey report; selecting a plot outside the group ends it", () => {
    const s = useStore.getState;
    s().selectParcel(P(1), 0, 0);
    s().startAdding();
    s().stopAdding();
    expect(s().group).toEqual([]);
    s().startAdding();
    s().toggleInGroup(P(2), 0, 0);
    s().stopAdding();
    expect(s().group).toHaveLength(2);
    s().selectParcel(P(1), 0, 0);
    expect(s().group).toHaveLength(2);
    s().focusSurvey(2);
    expect(s().parcel.id).toBe(2);
    s().selectParcel(P(9), 0, 0);
    expect(s().group).toEqual([]);
  });

  it("closing the plot panel ends the group", () => {
    useStore.getState().selectParcel(P(1), 0, 0);
    useStore.getState().startAdding();
    useStore.getState().clearParcel();
    expect(useStore.getState()).toMatchObject({ group: [], adding: false, parcel: null });
  });
});

describe("dialogs", () => {
  it("closing by the user also stops the land-report run", () => {
    useStore.setState({ chain: { steps: ["ec"], i: 0 } });
    useStore.getState().openDialog("ec");
    useStore.getState().closeDialog();
    expect(useStore.getState().chain).not.toBeNull();
    useStore.getState().openDialog("ec");
    useStore.getState().closeDialog({ byUser: true });
    expect(useStore.getState().chain).toBeNull();
    expect(useStore.getState().dialog).toBeNull();
  });
});
