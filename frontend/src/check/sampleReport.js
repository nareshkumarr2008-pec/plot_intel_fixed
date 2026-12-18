// The sample report ("See a sample report" on the home page): a made-up plot in a made-up village with made-up
// records, so a first-time visitor can see what a report looks like before typing their own survey number.
export const SAMPLE_PARCEL = Object.freeze({
  id: "sample",
  survey_no: "148",
  subdiv: "2",
  village: "Example village",
  taluk: "Example taluk",
  district: "Chengalpattu",
  lgd: 0,
  area_sqm: 2226,
  centroid: [12.7875, 80.2214],
  geometry: {
    type: "Polygon",
    coordinates: [[[80.2210, 12.7871], [80.2218, 12.7872], [80.2219, 12.7879], [80.2211, 12.7880], [80.2210, 12.7871]]],
  },
  road_widening: { status: "clear", corridor: [], notices: [], nearest_nh: { road: "NH-332A", distance_m: 2400 }, sources_checked: ["NH centre lines", "Gazette"] },
});

const WHEN = "2026-12-01T10:00:00Z";

export const SAMPLE_FACTS = Object.freeze({
  ec: {
    survey: "148/2",
    subdiv: "2",
    sro: "Example SRO",
    from: "1994-01-01",
    to: "2026-10-31",
    nil: false,
    source: "tnreginet",
    when: WHEN,
  },
  loans: {
    open_loans: 1,
    method: "rules",
    unmatched_closers: [],
    entries: [
      { doc_no: "100/1999", date: "01/02/1999", nature: "Sale deed", kind: "sale", executant: "A. Kannan", claimant: "R. Selvam" },
      { doc_no: "300/2021", date: "11/05/2021", nature: "Mortgage", kind: "loan", executant: "R. Selvam", claimant: "Example Bank", amount: "900000" },
    ],
    loans: [{ doc_no: "300/2021", date: "11/05/2021", nature: "Mortgage", amount: "900000", status: "open", claimant: "Example Bank", closed_by: [] }],
  },
  patta: {
    source: "tngis",
    when: WHEN,
    surveys: ["148"],
    fields: { "Owner(s)": "R. Selvam", "Land type": "Punjai" },
    rows: [],
  },
});
