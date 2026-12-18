import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, fireEvent, within } from "@testing-library/react";

vi.mock("../lib/dataSource.js", async (orig) => ({
  ...(await orig()),
  DS: {
    searchVillages: vi.fn(async () => [
      { code: 629418, name: "Kelambakkam", taluk: "Tiruporur", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", taluk: "Katpadi", district: "Vellore" },
    ]),
  },
}));

vi.mock("../lib/deepLink.js", () => ({ openService: vi.fn() }));

const { useStore } = await import("../store/useStore.js");
const { openService } = await import("../lib/deepLink.js");
const { default: SearchCard } = await import("./SearchCard.jsx");

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  location.hash = "";
  useStore.setState({ meta: { districts: [{ name: "Chengalpattu" }, { name: "Vellore" }] } });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const typeVillage = async (text) => {
  fireEvent.change(screen.getByLabelText("Village"), { target: { value: text } });
  await vi.advanceTimersByTimeAsync(250);
};

describe("SearchCard", () => {
  it("opens the service a link asked for once the village is picked", async () => {
    const matches = [
      { code: 629418, name: "Kelambakkam", taluk: "Tiruporur", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", taluk: "Katpadi", district: "Vellore" },
    ];
    useStore.setState({
      homeSearch: { text: "Kelambakkam", district: "", survey: "148", matches, service: { dialog: ["ec", {}], name: "EC" } },
    });
    render(<SearchCard />);
    expect(screen.getByRole("status").textContent).toBe(
      "More than one village has this name. Choose yours from the list, then EC opens for it.",
    );
    const list = screen.getByRole("listbox", { name: "Villages" });
    fireEvent.click(within(list).getByText("Tiruporur, Chengalpattu").closest("button"));
    fireEvent.click(screen.getByRole("button", { name: "Open EC" }));
    expect(openService).toHaveBeenCalledWith("629418", "148", ["ec", {}]);
    expect(location.hash).toBe("");
  });

  it("arrives filled in from a link whose village name fits several villages", async () => {
    const matches = [
      { code: 629418, name: "Kelambakkam", taluk: "Tiruporur", district: "Chengalpattu" },
      { code: 111, name: "Kelambakkam", taluk: "Katpadi", district: "Vellore" },
    ];
    useStore.setState({ homeSearch: { text: "Kelambakkam", district: "", survey: "148", matches } });
    render(<SearchCard />);
    expect(screen.getByLabelText("Village").value).toBe("Kelambakkam");
    expect(screen.getByLabelText("Survey number").value).toBe("148");
    expect(screen.getByRole("status").textContent).toBe("More than one village has this name. Choose yours from the list.");
    const list = screen.getByRole("listbox", { name: "Villages" });
    expect(within(list).getAllByRole("option")).toHaveLength(2);
    expect(useStore.getState().homeSearch).toBeNull();
    fireEvent.click(within(list).getByText("Katpadi, Vellore").closest("button"));
    fireEvent.click(screen.getByRole("button", { name: "Check this plot" }));
    expect(location.hash).toBe("#report/111/148");
  });

  it("asks for a village from the list before checking", () => {
    render(<SearchCard />);
    fireEvent.click(screen.getByRole("button", { name: "Check this plot" }));
    expect(screen.getByRole("alert").textContent).toBe("Choose your village from the list.");
    expect(location.hash).toBe("");
  });

  it("lists only the chosen district's villages and opens the report", async () => {
    render(<SearchCard />);
    fireEvent.change(screen.getByLabelText("District"), { target: { value: "Chengalpattu" } });
    await typeVillage("Kelam");
    const options = within(await screen.findByRole("listbox", { name: "Villages" })).getAllByRole("option");
    expect(options).toHaveLength(1);
    fireEvent.click(options[0]);
    expect(screen.getByText("Tiruporur, Chengalpattu")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Check this plot" }));
    expect(screen.getByRole("alert").textContent).toMatch(/survey number/);
    fireEvent.change(screen.getByLabelText("Survey number"), { target: { value: " 148/2 " } });
    fireEvent.click(screen.getByRole("button", { name: "Check this plot" }));
    expect(location.hash).toBe("#report/629418/148%2F2");
  });
});
