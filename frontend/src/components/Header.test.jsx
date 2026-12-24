import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent, cleanup } from "@testing-library/react";

const hit = { id: 9, match: "parent", requested: "148/1A2", shown: "148/1", rev_codes: {} };
vi.mock("../lib/dataSource.js", async (orig) => ({
  ...(await orig()),
  DS: { searchVillages: vi.fn(async () => [{ code: "V1", name: "Vilathuppatti", lng: 78, lat: 10 }]) },
}));
vi.mock("../map/navigation.js", () => ({
  goTo: vi.fn(async () => {
    useStore.setState({ parcel: hit });
    return hit;
  }),
}));
const { useStore } = await import("../store/useStore.js");
const { subFor } = await import("../lib/subdiv.js");
const { DS } = await import("../lib/dataSource.js");
const { default: Header } = await import("./Header.jsx");

async function search(survey) {
  fireEvent.change(screen.getByLabelText("Village"), { target: { value: "Vila" } });
  fireEvent.click(await screen.findByText("Vilathuppatti"));
  fireEvent.change(screen.getByLabelText("Survey number"), { target: { value: survey } });
  fireEvent.click(screen.getByText("Find"));
}

describe("Header search", () => {
  it("clearing the box closes the list even when an earlier search answers late", async () => {
    vi.useFakeTimers();
    let answer;
    DS.searchVillages.mockImplementationOnce(() => new Promise((r) => (answer = r)));
    render(<Header />);
    const box = screen.getByLabelText("Village");
    fireEvent.change(box, { target: { value: "Vila" } });
    await vi.advanceTimersByTimeAsync(250);
    fireEvent.change(box, { target: { value: "V" } });
    await vi.advanceTimersByTimeAsync(250);
    answer([{ code: "V1", name: "Vilathuppatti", lng: 78, lat: 10 }]);
    await vi.advanceTimersByTimeAsync(0);
    vi.useRealTimers();
    expect(screen.queryByText("Vilathuppatti")).toBeNull();
  });

  it("villages in the list are buttons", async () => {
    render(<Header />);
    fireEvent.change(screen.getByLabelText("Village"), { target: { value: "Vila" } });
    expect((await screen.findByText("Vilathuppatti")).closest("button")).toBeTruthy();
  });

  beforeEach(() => {
    cleanup();
    useStore.setState({ parcel: null, meta: null });
  });

  it("explains a parent-survey match and hides it once another plot is selected", async () => {
    render(<Header />);
    await search("148/1A2");
    await waitFor(() => expect(screen.getByText(/Survey 148\/1A2 is not in the map data/)).toBeTruthy());
    expect(useStore.getState().getFacts(hit).subdiv_used).toBe("1A2");
    useStore.setState({ parcel: { id: 10 } });
    await waitFor(() => expect(screen.queryByText(/is not in the map data/)).toBeNull());
  });

  it("a bare survey search clears a previously remembered sub-division", async () => {
    useStore.setState({
      parcel: hit,
      facts: { [hit.id]: { subdiv_used: "1A2", subdiv_choice: "1A2" } },
    });
    render(<Header />);

    await search("148");

    expect(useStore.getState().getFacts(hit).subdiv_choice).toBe("All");
    expect(subFor(hit)).toBe("");
  });

  it("keeps showing the selected district and fits the map to its bounds", () => {
    const fitBounds = vi.fn();
    useStore.setState({
      meta: {
        districts: [
          { code: "D1", name: "Ariyalur", bbox: [79, 11, 79.5, 11.3] },
          { code: "D2", name: "Chengalpattu", bbox: [79.8, 12.4, 80.2, 12.9] },
        ],
      },
      mapApi: { fitBounds },
    });
    render(<Header />);
    const select = screen.getByLabelText("Go to district");
    fireEvent.change(select, { target: { value: "1" } });
    expect(select.value).toBe("1");
    expect(select.options[select.selectedIndex].text).toBe("Chengalpattu");
    expect(fitBounds).toHaveBeenCalledWith(
      [
        [79.8, 12.4],
        [80.2, 12.9],
      ],
      { padding: 30 },
    );
  });

  it("closes the village dropdown when clicking outside the search form", async () => {
    render(
      <div>
        <Header />
        <div data-testid="map-area">map</div>
      </div>,
    );
    fireEvent.change(screen.getByLabelText("Village"), { target: { value: "Vila" } });
    expect(await screen.findByText("Vilathuppatti")).toBeTruthy();
    fireEvent.mouseDown(screen.getByTestId("map-area"));
    await waitFor(() => expect(screen.queryByText("Vilathuppatti")).toBeNull());
  });

  it("filters village search by the selected district and submits single-match Enter", async () => {
    useStore.setState({
      meta: {
        districts: [
          { code: "D1", name: "Ariyalur", bbox: [79, 11, 79.5, 11.3] },
          { code: "D2", name: "Chengalpattu", bbox: [79.8, 12.4, 80.2, 12.9] },
        ],
      },
      mapApi: { fitBounds: vi.fn(), flyTo: vi.fn() },
    });
    render(<Header />);
    fireEvent.change(screen.getByLabelText("Go to district"), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("Village"), { target: { value: "Vila" } });
    await screen.findByText("Vilathuppatti");
    expect(DS.searchVillages).toHaveBeenLastCalledWith("Vila", "Chengalpattu");

    fireEvent.change(screen.getByLabelText("Survey number"), { target: { value: "148/1A2" } });
    fireEvent.click(screen.getByText("Find"));
    await waitFor(() => expect(screen.getByText(/Survey 148\/1A2 is not in the map data/)).toBeTruthy());
  });
});
