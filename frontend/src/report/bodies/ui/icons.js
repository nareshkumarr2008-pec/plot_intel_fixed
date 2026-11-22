// Line-icon geometry (Form / Field style: 20px, no fill, 1.6 stroke, round caps). Data only; see Icon.jsx.
const P = (d) => ({ t: "path", d });

export const ICONS = {
  plot: [P("M4 20 9 4l6 3 5-3-3 16-6-3z"), P("M9 4l2 13M15 7l-4 10")],
  coin: [
    { t: "circle", cx: 12, cy: 12, r: 8 },
    P("M9 9h6M9 12h6M11 9c3 0 3 6-2 6l5 3"),
  ],
  road: [P("M8 3 5 21M16 3l3 18M12 4v3M12 10v3M12 16v3")],
  doc: [P("M7 3h7l4 4v14H7z"), P("M14 3v4h4M10 12h5M10 16h5")],
  ruler: [P("M4 16 16 4l4 4L8 20z"), P("M8 12l2 2M11 9l2 2M14 6l2 2")],
  spark: [
    P("M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"),
  ],
  arrow: [P("M5 12h14M13 6l6 6-6 6")],
  check: [P("m5 12 4 4 10-10")],
  alert: [P("M12 4 2.5 20h19z"), P("M12 10v4M12 17v.5")],
  sun: [
    { t: "circle", cx: 12, cy: 12, r: 4 },
    P("M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"),
  ],
  down: [P("M12 4v12M6 11l6 6 6-6M5 20h14")],
  close: [P("M6 6l12 12M18 6 6 18")],
  open: [P("M14 4h6v6M20 4l-9 9M18 14v6H4V6h6")],
};
