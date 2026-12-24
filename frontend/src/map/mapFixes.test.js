import { beforeEach, describe, expect, it, vi } from "vitest";
import { createLoaders } from "./loaders.js";
import { EMPTY } from "./layers.js";
import { goTo } from "./navigation.js";
import { useStore } from "../store/useStore.js";

const mockDS = vi.hoisted(() => ({
  findParcel: vi.fn(),
  villagesInView: vi.fn(),
  parcelsInView: vi.fn(),
  tasmacInView: vi.fn(),
}));

vi.mock("../lib/dataSource.js", () => ({ DS: mockDS }));

function makeDeferred() {
  let resolve, reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeFakeMap(initialBounds = [80, 13, 80.1, 13.1], initialZoom = 17) {
  let bounds = initialBounds;
  let zoom = initialZoom;
  const data = {};
  const sources = {};
  const mkSource = (name) => {
    sources[name] = {
      setData: (fc) => {
        data[name] = fc;
      },
    };
    return sources[name];
  };
  ["villages", "village-labels", "surveys", "survey-labels", "tasmac", "tasmac-labels", "tasmac-link-labels"].forEach(
    mkSource,
  );
  return {
    getBounds: () => ({
      getWest: () => bounds[0],
      getSouth: () => bounds[1],
      getEast: () => bounds[2],
      getNorth: () => bounds[3],
    }),
    getZoom: () => zoom,
    getSource: (name) => sources[name],
    setView: (b, z) => {
      bounds = b;
      zoom = z;
    },
    data,
  };
}

describe("audit regression fixes (M02-M06)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useStore.setState({ parcel: null, pin: null, hint: "", status: "", mapApi: { flyTo: vi.fn() } });
  });

  it("M02: goTo ignores older search responses resolving after newer ones", async () => {
    const a = makeDeferred();
    const b = makeDeferred();
    const parcelA = { id: 1, survey_no: "1", centroid: [13.0, 80.0] };
    const parcelB = { id: 2, survey_no: "2", centroid: [13.1, 80.1] };
    mockDS.findParcel.mockImplementation((_v, s) => (s === "1" ? a.promise : b.promise));

    const pA = goTo("V1", "1");
    const pB = goTo("V1", "2");
    b.resolve(parcelB);
    await pB;
    expect(useStore.getState().parcel?.id).toBe(2);

    a.resolve(parcelA);
    await pA;
    expect(useStore.getState().parcel?.id).toBe(2);
  });

  it("M03/M04: loadVillages skips caching incomplete responses and aborts pending request on cache hit", async () => {
    const map = makeFakeMap([80, 13, 80.1, 13.1], 10);
    const loaders = createLoaders(map);

    const incomplete = { type: "FeatureCollection", features: [{ id: 1 }], complete: false, truncated: true };
    mockDS.villagesInView.mockResolvedValueOnce(incomplete);
    await loaders.loadVillages();
    expect(mockDS.villagesInView).toHaveBeenCalledTimes(1);

    const completeA = { type: "FeatureCollection", features: [{ id: 2 }], complete: true, truncated: false };
    mockDS.villagesInView.mockResolvedValueOnce(completeA);
    await loaders.loadVillages();
    expect(mockDS.villagesInView).toHaveBeenCalledTimes(2);

    const pendingB = makeDeferred();
    let bSignal;
    mockDS.villagesInView.mockImplementationOnce((_b, _z, o) => {
      bSignal = o.signal;
      return pendingB.promise;
    });
    map.setView([81, 14, 81.1, 14.1], 10);
    const bReq = loaders.loadVillages();
    expect(bSignal.aborted).toBe(false);

    map.setView([80.02, 13.02, 80.08, 13.08], 10);
    await loaders.loadVillages();
    expect(bSignal.aborted).toBe(true);
    pendingB.resolve({ type: "FeatureCollection", features: [{ id: 999 }], complete: true });
    await bReq;
    expect(map.data.villages.features[0].id).toBe(2);
  });

  it("M05: loadSurveys clears loading status when zooming out below SURVEY_MIN_ZOOM", async () => {
    const map = makeFakeMap([80, 13, 80.1, 13.1], 17);
    const loaders = createLoaders(map);
    const pending = makeDeferred();
    let sig;
    mockDS.parcelsInView.mockImplementationOnce((_b, o) => {
      sig = o.signal;
      return pending.promise;
    });
    const req = loaders.loadSurveys();
    expect(useStore.getState().status).toBe("Loading survey plots…");

    map.setView([80, 13, 80.1, 13.1], 12);
    await loaders.loadSurveys();
    expect(sig.aborted).toBe(true);
    expect(useStore.getState().status).toBe("");
    expect(map.data.surveys).toEqual(EMPTY);
    pending.resolve({ type: "FeatureCollection", features: [{ id: 1 }], truncated: false });
    await req;
  });

  it("M06: loadTasmac clears sources below min zoom even after a truncated response", async () => {
    const map = makeFakeMap([80, 13, 80.1, 13.1], 17);
    const loaders = createLoaders(map);
    mockDS.tasmacInView.mockResolvedValueOnce({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: { no: 1 } }],
      truncated: true,
    });
    await loaders.loadTasmac();
    expect(map.data.tasmac.features).toHaveLength(1);

    map.setView([80, 13, 80.1, 13.1], 10);
    await loaders.loadTasmac();
    expect(map.data.tasmac).toEqual(EMPTY);
    expect(map.data["tasmac-labels"]).toEqual(EMPTY);
  });
});
