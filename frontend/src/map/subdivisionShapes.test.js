import { beforeEach, describe, expect, it, vi } from "vitest";

const { request, findParcel } = vi.hoisted(() => ({ request: vi.fn(), findParcel: vi.fn() }));
vi.mock("../lib/dataSource.js", () => ({
  DS: { surveySubdivisions: (...args) => request(...args), findParcel: (...args) => findParcel(...args) },
}));

const {
  clearSubdivisionCache,
  loadSurveySubdivisions,
  loadViewportSubdivisions,
  normalizeSubdivisionFeatures,
  pointInSubdivision,
  subdivisionMetrics,
} = await import("./subdivisionShapes.js");
const { addBaseLayers } = await import("./layers.js");
const { useStore } = await import("../store/useStore.js");

const parcel = {
  lgd: "629287",
  survey_no: "102",
  rev_codes: { district: "01", taluk: "02", village: "003" },
};

const response = {
  status: "success",
  features: {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { sub: "2A", centroid: [12.9, 80.01] },
        geometry: { type: "Polygon", coordinates: [[[80, 12], [80.01, 12], [80.01, 12.01], [80, 12]]] },
      },
      {
        type: "Feature",
        properties: { sub: ".." },
        geometry: { type: "Polygon", coordinates: [] },
      },
    ],
  },
  labels: {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { sub: "2A", label: "102/2A" },
        geometry: { type: "Point", coordinates: [80.005, 12.005] },
      },
    ],
  },
};

describe("subdivision geometry", () => {
  beforeEach(() => {
    clearSubdivisionCache();
    request.mockReset();
    findParcel.mockReset();
  });

  it("keeps only valid polygon subdivision codes and carries map labels", () => {
    const result = normalizeSubdivisionFeatures(response, parcel);
    expect(result.polygons).toHaveLength(1);
    expect(result.polygons[0].properties).toMatchObject({
      sub: "2A",
      label: "102/2A",
      surveyKey: "629287/102",
      lgd: "629287",
    });
    expect(result.labels).toHaveLength(1);
    expect(result.labels[0].geometry.coordinates).toEqual([80.005, 12.005]);
    expect(result.polygons[0].properties.area_sqm).toBeGreaterThan(0);
    expect(result.polygons[0].properties.bbox).toEqual([80, 12, 80.01, 12.01]);
  });

  it("creates a centered survey/subdivision label when TNGIS omits label points", () => {
    const result = normalizeSubdivisionFeatures(
      { ...response, labels: { type: "FeatureCollection", features: [] } },
      parcel,
    );

    expect(result.labels).toHaveLength(1);
    expect(result.labels[0].properties.label).toBe("102/2A");
    expect(result.labels[0].geometry.coordinates).toEqual([80.006667, 12.003333]);
  });

  it("reuses the fetched polygons for the same village and parent survey", async () => {
    request.mockResolvedValue(response);

    const first = await loadSurveySubdivisions(parcel);
    const second = await loadSurveySubdivisions(parcel);

    expect(first.status).toBe("success");
    expect(second.status).toBe("success");
    expect(request).toHaveBeenCalledTimes(1);
  });

  it("calculates a geometry centroid, area, and bounding box", () => {
    const metrics = subdivisionMetrics(response.features.features[0].geometry);
    expect(metrics.area_sqm).toBeGreaterThan(0);
    expect(metrics.centroid[0]).toBeCloseTo(12.003333, 5);
    expect(metrics.centroid[1]).toBeCloseTo(80.006667, 5);
    expect(metrics.bbox).toEqual([80, 12, 80.01, 12.01]);
  });

  it("keeps survey boundaries pink while subdivision boundaries remain white", () => {
    const layers = [];
    addBaseLayers({ addSource: vi.fn(), addLayer: (layer) => layers.push(layer) });

    expect(layers.find((layer) => layer.id === "survey-line").paint["line-color"]).toBe("#e91e63");
    expect(layers.find((layer) => layer.id === "subdivision-outline").paint["line-color"]).toBe("#ffffff");
  });

  it("uses polygon containment and excludes holes", () => {
    const geometry = {
      type: "Polygon",
      coordinates: [
        [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]],
        [[1, 1], [1, 3], [3, 3], [3, 1], [1, 1]],
      ],
    };
    expect(pointInSubdivision([0.5, 0.5], geometry)).toBe(true);
    expect(pointInSubdivision([2, 2], geometry)).toBe(false);
  });

  it("loads visible surveys in center-first batches beyond the first six", async () => {
    useStore.setState({ parcel: null, layerOn: { village: true, survey: true } });
    const visible = Array.from({ length: 8 }, (_, index) => {
      const lon = 80 + index / 1000;
      const lat = 12 + index / 1000;
      return {
        properties: { v: "629287", s: String(index + 1) },
        geometry: { type: "Point", coordinates: [lon, lat] },
      };
    });
    const shapeResponse = {
      status: "success",
      features: response.features,
      labels: response.labels,
    };
    findParcel.mockImplementation(async (village, survey) => ({
      ...parcel,
      id: Number(survey),
      survey_no: survey,
      centroid: [12, 80],
    }));
    request.mockResolvedValue(shapeResponse);
    const map = {
      getZoom: () => 17,
      getCenter: () => ({ lng: 80.004, lat: 12.004 }),
      getLayer: () => true,
      queryRenderedFeatures: () => visible,
    };

    await loadViewportSubdivisions(map, () => false);

    expect(findParcel).toHaveBeenCalledTimes(8);
    expect(findParcel.mock.calls[0][1]).toBe("5");
    expect(request).toHaveBeenCalledTimes(8);
  });
});
