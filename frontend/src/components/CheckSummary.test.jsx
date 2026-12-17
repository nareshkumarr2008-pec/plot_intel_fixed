import { render, screen } from "@testing-library/react";
import { afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
import CheckSummary, { pickChips, NOTHING_CHECKED } from "./CheckSummary.jsx";
import StatusChip from "./StatusChip.jsx";

afterEach(cleanup);

describe("<StatusChip>", () => {
  it.each([
    ["clear", "Clear", "st-clear"],
    ["confirm", "Check", "st-confirm"],
    ["adverse", "Problem", "st-adverse"],
    ["not_checked", "Not checked", "st-none"],
  ])("%s shows the word %s next to the colour", (status, word, cls) => {
    const { container } = render(<StatusChip status={status} />);
    const chip = container.querySelector(".st-chip");
    expect(chip.className).toContain(cls);
    expect(chip.textContent).toBe(word);
  });

  it("an unknown status is shown as not checked", () => {
    const { container } = render(<StatusChip status="maybe" />);
    expect(container.querySelector(".st-chip").className).toContain("st-none");
    expect(container.textContent).toBe("Not checked");
  });

  it("a label is shown, and the status word is still there for screen readers", () => {
    const { container } = render(<StatusChip status="clear" label="No open loans" />);
    expect(container.querySelector(".st-sr").textContent).toBe("Clear: ");
    expect(container.textContent).toBe("Clear: No open loans");
  });

  it("the word is not repeated when the label already says it", () => {
    const { container } = render(<StatusChip status="not_checked" label="Not checked yet" />);
    expect(container.querySelector(".st-sr")).toBeNull();
  });
});

describe("<CheckSummary>", () => {
  it("shows 'Not checked yet' when there is nothing to show", () => {
    render(<CheckSummary items={[]} />);
    expect(screen.getByRole("list", { name: "Check summary" }).textContent).toBe(NOTHING_CHECKED);
  });

  it("shows at most three chips, worst first, keeping order within a status", () => {
    const items = [
      { status: "clear", label: "No open loans" },
      { status: "clear", label: "Patta matches seller" },
      { status: "confirm", label: "EC covers 12 years" },
      { status: "clear", label: "DTCP approved" },
      { status: "adverse", label: "Listed as Waqf land" },
    ];
    render(<CheckSummary items={items} />);
    const chips = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(chips).toEqual(["Problem: Listed as Waqf land", "Check: EC covers 12 years", "Clear: No open loans"]);
  });

  it("pickChips skips items without a label and honours max", () => {
    expect(pickChips([{ status: "clear" }, null, { status: "clear", label: "A" }, { status: "clear", label: "B" }], 1)).toEqual([
      { status: "clear", label: "A" },
    ]);
  });
});
