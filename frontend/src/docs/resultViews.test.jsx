import { renderToStaticMarkup } from "react-dom/server";
import { TngisResult, GuidelineResult, WaqfResult } from "./resultViews.jsx";

describe("result views", () => {
  it("TngisResult shows tables, mismatch, facilities", () => {
    const html = renderToStaticMarkup(
      <TngisResult
        r={{
          info: { ulpin: "U1", survey: "9", subdiv: "1", survey_mismatch: true },
          owners: [["Owner"], ["<b>x</b>"]],
          guideline_error: "none",
          facilities: { School: [{ name: "S1", km: 2 }, { name: "S2", km: 3 }], Empty: [] },
          fmb: { file: "f.pdf" },
          patta_view: { file: "patta_1.png" },
        }}
        p={{ survey_no: "9", village: "Kovur" }}
      />,
    );
    expect(html).toContain("<th>ULPIN</th><td>U1</td>");
    expect(html).toContain("opened survey 9, not the one");
    expect(html).toContain("&lt;b&gt;x&lt;/b&gt;");
    expect(html).toContain("Get it from tnreginet instead");
    expect(html).toContain("Nearby government facilities (1 category, 2 places)");
    expect(html).toContain("Download Patta / Chitta");
    expect(html).toContain('href="/api/docs/tngis/file/patta_1.png"');
    expect(html).toContain("Download FMB sketch");
    expect(html).not.toContain("tngisEservicesFallback");
  });

  it("TngisResult prompts user to go to eservices portal with Patta link when Patta or FMB is unavailable", () => {
    const htmlFmbMissing = renderToStaticMarkup(
      <TngisResult
        r={{
          info: { survey: "102", subdiv: "2A" },
          record_kind: "fmb",
          fmb_error: "The GI Viewer did not finish loading the official FMB sketch.",
        }}
        p={{ survey_no: "102", subdiv: "2A" }}
      />,
    );
    expect(htmlFmbMissing).toContain("FMB sketch could not be fetched from the GI Viewer.");
    expect(htmlFmbMissing).toContain('href="https://eservices.tn.gov.in/"');
    expect(htmlFmbMissing).toContain('href="https://eservices.tn.gov.in/login/ViewChitta.html"');

    const htmlPattaMissing = renderToStaticMarkup(
      <TngisResult
        r={{
          info: { survey: "108", subdiv: "2" },
          record_kind: "patta",
          patta_error: "no record found",
        }}
        p={{ survey_no: "108", subdiv: "2" }}
      />,
    );
    expect(htmlPattaMissing).toContain("Patta / Chitta could not be fetched from the GI Viewer.");
    expect(htmlPattaMissing).toContain('href="https://eservices.tn.gov.in/"');
    expect(htmlPattaMissing).toContain('href="https://eservices.tn.gov.in/login/ViewChitta.html"');
  });
  it("GuidelineResult", () => {
    expect(renderToStaticMarkup(<GuidelineResult r={{ status: "x", message: "m" }} />)).toContain("m");
    const html = renderToStaticMarkup(
      <GuidelineResult
        r={{
          status: "success",
          best: { survey: "1/2", value_british: "Rs 5" },
          rows: [{ survey: "1" }, { survey: "1/2" }],
          place: { sro: "A", reg_village: "B" },
        }}
      />,
    );
    expect(html).toContain("closest row");
    expect(html).toContain("All 2 rows for survey 1");
  });
  it("WaqfResult states", () => {
    const base = { institutions_checked: 1, institutions_found: 2, scope: "village", land_rows_read: 3 };
    expect(renderToStaticMarkup(<WaqfResult r={{ ...base, status: "waqf", matches: [{ waqf_name: "N", waqf_id: 7 }] }} />)).toContain(
      "listed as Waqf land",
    );
    expect(renderToStaticMarkup(<WaqfResult r={{ ...base, status: "check", check: [] }} />)).toContain("Possible match");
    expect(renderToStaticMarkup(<WaqfResult r={{ ...base, status: "clear", searched: { survey_no: "5", village: "V" } }} />)).toContain(
      "No entry for survey 5 in V",
    );
  });
});
