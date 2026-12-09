import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import TransitDialog from "./TransitDialog.jsx";
import { useStore } from "../store/useStore.js";
import { busStandTile, fmtKm, railwayStationTile, transitUrl } from "./transitLogic.js";
import { TONE } from "../lib/status.js";

const PARCEL = {
  id: 42,
  district: "Chennai",
  taluk: "Egmore",
  village: "Egmore",
  survey_no: "123",
  subdiv: "1",
  centroid: [13.08, 80.27],
};

describe("transitLogic", () => {
  it("formats km cleanly in metres under 1 km", () => {
    expect(fmtKm(0.32)).toBe("320 m");
    expect(fmtKm(2.45)).toBe("2.45 km");
  });

  it("builds railway and bus lookup URLs from pin or centroid", () => {
    expect(transitUrl("railway", PARCEL, { lat: 13.0825, lng: 80.272 })).toBe(
      "/api/nearby-railway?lat=13.0825&lng=80.272&district=Chennai",
    );
    expect(transitUrl("bus", PARCEL, null)).toBe("/api/nearby-bus?lat=13.08&lng=80.27");
  });

  it("returns expected tile tones and labels", () => {
    expect(railwayStationTile({})).toEqual({ tone: "", text: "Railway station" });
    expect(railwayStationTile({ railwayStation: { track: { distance_km: 0.3, is_too_close: true } } })).toEqual({
      tone: TONE.confirm,
      text: "Track: 300 m",
    });
    expect(railwayStationTile({ railwayStation: { station: { name: "Egmore", distance_km: 1.5 }, track: { distance_km: 1.2, is_too_close: false } } })).toEqual({
      tone: TONE.clear,
      text: "Railway: 1.50 km",
    });
    expect(busStandTile({})).toEqual({ tone: "", text: "Bus stand" });
    expect(busStandTile({ busStand: { bus_stand: { name: "CMBT", distance_km: 4.2 } } })).toEqual({
      tone: TONE.clear,
      text: "Bus: 4.20 km",
    });
  });
});

describe("TransitDialog", () => {
  beforeEach(() => {
    useStore.setState({ parcel: PARCEL, pin: { lat: 13.0825, lng: 80.272 }, facts: {}, dialog: null });
    vi.restoreAllMocks();
  });

  it("fetches and renders railway station, track, and metro in Chennai", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        station: { name: "Chennai Central", distance_km: 0.14 },
        track: { distance_km: 0.06, is_too_close: true },
        metro: { name: "Central Metro", distance_km: 0.12 },
        in_chennai: true,
      }),
    });

    render(<TransitDialog mode="railway" />);

    await waitFor(() => expect(screen.getByText("Chennai Central")).toBeTruthy());
    expect(screen.getByText("140 m")).toBeTruthy();
    expect(screen.getByText("Central Metro")).toBeTruthy();
    expect(useStore.getState().getFacts(PARCEL).railwayStation.station.name).toBe("Chennai Central");
  });

  it("fetches and renders bus stand and bus stop", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        bus_stand: { name: "Thiruvarur New Bus Stand", distance_km: 1.45 },
        bus_stop: { name: "Vilamal Bus Stop", distance_km: 0.4 },
      }),
    });

    render(<TransitDialog mode="bus" />);

    await waitFor(() => expect(screen.getByText("Thiruvarur New Bus Stand")).toBeTruthy());
    expect(screen.getByText("Vilamal Bus Stop")).toBeTruthy();
    expect(screen.getByText("400 m")).toBeTruthy();
    expect(useStore.getState().getFacts(PARCEL).busStand.bus_stand.name).toBe("Thiruvarur New Bus Stand");
  });
});
