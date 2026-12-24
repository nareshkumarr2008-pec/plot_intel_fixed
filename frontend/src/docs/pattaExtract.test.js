import { describe, it, expect } from "vitest";
import {
  extractLandTypeLabel,
  extractPattaFields,
  formatExtentAres,
  tamilToEnglishName,
} from "./pattaExtract.js";

describe("pattaExtract", () => {
  it("transliterates Tamil owner names and preserves proper initials (sa->S, si->C, ka->K)", () => {
    expect(tamilToEnglishName("ச. குமார்")).toBe("S. Kumar");
    expect(tamilToEnglishName("சி. ராமசாமி")).toBe("C. Ramasami");
    expect(tamilToEnglishName("சீ. முருகன்")).toBe("C. Murukan");
    expect(tamilToEnglishName("க. செல்வம்")).toBe("K. Selvam");
    expect(tamilToEnglishName("R. Ramasamy")).toBe("R. Ramasamy");
  });

  it("converts extent in Ares to sq feet and sq metres", () => {
    const ext = formatExtentAres("0 - 12.50");
    expect(ext).not.toBeNull();
    expect(ext.ares).toBe(12.5);
    expect(ext.sqm).toBe(1250);
    expect(ext.label).toContain("12.5 Ares");
    expect(ext.label).toContain("13,455 sq ft");
    expect(ext.label).toContain("1,250 sq m");
  });

  it("extracts only the 4 required Patta fields", () => {
    const out = extractPattaFields({
      info: { ulpin: "7537ULPIN", lgd: "629287", survey: "101", subdiv: "2" },
      landDetailsRows: [
        ["Patta Number", "452"],
        ["Land Type", "நஞ்சை (Nanjai)"],
        ["Extent", "0 - 12.50"],
        ["Kist / Tax", "Rs. 12"],
      ],
      owners: [
        ["Sl. No", "Owner Name"],
        ["1", "சி. குமார்"],
      ],
    });
    expect(out.map(([k]) => k)).toEqual(["Patta No.", "Land type", "Extent", "Owner name (English)"]);
    expect(out[0][1]).toBe("452");
    expect(out[1][1]).toBe("Nanjai (Wet)");
    expect(out[2][1]).toContain("sq ft");
    expect(out[2][1]).toContain("sq m");
    expect(out[3][1]).toBe("C. Kumar");
  });

  it("extracts highlighted Land type label for A-Register", () => {
    expect(extractLandTypeLabel({ landDetailsRows: [["Classification", "புஞ்சை (Dry)"]] })).toBe("Punjai (Dry)");
    expect(extractLandTypeLabel({ land: { labels: ["Grama Natham"] } })).toBe("Grama Natham");
  });
});
