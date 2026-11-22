// The plot panel (legacy #info + show()): details of the clicked plot, the map checks, and the
// "Documents and checks" tiles. Tile colours come from the plot's facts (docs/tiles.js), never from the DOM.
import { useRef } from "react";
import { useStore, useFacts } from "../store/useStore.js";
import { goTo } from "../map/navigation.js";
import { openReport } from "../report/openReport.js";
import { loanTile, aregTile, waqfTile } from "../docs/tiles.js";
import Ico from "./parts/Ico.jsx";
import Tile from "./parts/Tile.jsx";
import { rwCheck, waterCheck, gwCheck, powerCheck, burialCheck, nearbyCheck, tasmacCheck } from "./checks.jsx";

const ready = (t) => `ready${t.cls ? " " + t.cls : ""}`;

export default function PlotPanel() {
  const p = useStore((s) => s.parcel);
  const pin = useStore((s) => s.pin);
  const F = useFacts(p);
  const refs = useRef({});
  if (!p) return null;
  const { openDialog, clearParcel, mapApi } = useStore.getState();

  const acres = p.area_sqm / 4046.86;
  const [cLat, cLng] = p.centroid; // centroid is [lat, lng]

  const showTasmac = (n) => {
    const pts = [...n.link, [cLng, cLat]];
    mapApi?.fitPoints(pts, {
      padding: { top: 90, bottom: 90, left: Math.min(470, mapApi.width() * 0.45), right: 90 }, // clear of the plot panel
      maxZoom: 17,
      duration: 900,
    });
  };

  const checks = {
    rw: rwCheck(p.road_widening),
    water: waterCheck(p.water),
    gw: gwCheck(p.groundwater),
    power: powerCheck(p.power),
    burial: burialCheck(p.burial),
    nearby: nearbyCheck(p.nearby),
    tasmac: tasmacCheck(p.tasmac, showTasmac),
  };
  const jump = (k) => () => refs.current[k]?.scrollIntoView({ behavior: "smooth", block: "center" });
  const box = (k) =>
    checks[k] ? (
      <div key={k} id={"box-" + k} ref={(el) => (refs.current[k] = el)} className={checks[k].cls}>
        {checks[k].body}
      </div>
    ) : null;
  /** a check tile: clicking it jumps to its details above (legacy forEach over [act, box]) */
  const checkTile = (k, id, icon, title, label) => (
    <Tile
      id={id}
      cls={checks[k]?.act || ""}
      icon={icon}
      title={title}
      onClick={jump(k)}
      pointer
    >
      {label}
    </Tile>
  );

  const loan = loanTile(F),
    areg = aregTile(F),
    waqf = waqfTile(F);

  return (
    <div id="info" style={{ display: "block" }}>
      <div className="hd">
        <b>
          Land <em>parcel</em>
        </b>
        <small id="iCoord">{pin ? `(${pin.lat.toFixed(6)}, ${pin.lng.toFixed(6)})` : ""}</small>
        <span
          className="x"
          id="iClose"
          role="button"
          tabIndex={0}
          aria-label="Close"
          onClick={clearParcel}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && clearParcel()}
        >
          <Ico>
            <path d="M6 6l12 12M18 6 6 18" />
          </Ico>
        </span>
      </div>
      <div className="bd">
        <div className="cards">
          <div className="card">
            <div className="k">District</div>
            <div className="v">{p.district}</div>
            <div className="c">LGD {p.lgd_district}</div>
          </div>
          <div className="card">
            <div className="k">Taluk</div>
            <div className="v">{p.taluk}</div>
            <div className="c">LGD {p.lgd_taluk}</div>
          </div>
          <div className="card">
            <div className="k">Village</div>
            <div className="v">{p.village}</div>
            <div className="c">LGD {p.lgd}</div>
          </div>
        </div>
        <div className="grid">
          <div>
            <div className="k">Survey Number</div>
            <div className="v big">{p.survey_no}</div>
          </div>
          <div>
            <div className="k">Sub div</div>
            <div className="v">{p.subdiv || "—"}</div>
          </div>
          <div>
            <div className="k">Centroid</div>
            <div className="v" style={{ fontSize: 12 }}>
              {p.centroid.join(", ")}
            </div>
          </div>
        </div>
        <div className="row">
          <b>Area (from boundary)</b>{" "}
          <span>
            {Math.round(p.area_sqm).toLocaleString()} m² · {acres.toFixed(2)} acre · {(acres * 100).toFixed(1)} cents ·{" "}
            {(p.area_sqm / 10000).toFixed(2)} ha
          </span>
        </div>
        <div className="row nb">
          <b>Adjoining surveys</b>{" "}
          <span id="iNb">
            {p.neighbours.length
              ? p.neighbours.map((n) => (
                  <span key={n} data-s={n} onClick={() => goTo(p.lgd, n)}>
                    {n}
                  </span>
                ))
              : "—"}
          </span>
        </div>
        {["rw", "water", "gw", "power", "burial", "nearby", "tasmac"].map(box)}

        <div className="actions-title">Documents and checks</div>
        <div className="actions">
          <Tile
            id="actTngis"
            cls="ready"
            title="Patta, FMB, ULPIN and guideline value from your TNGIS GI Viewer login (no OTP)"
            icon={
              <>
                <path d="M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z" />
                <path d="M9 3v15M15 6v15" />
              </>
            }
            onClick={() => openDialog("tngis")}
          >
            Patta + FMB (TNGIS)
          </Tile>
          <Tile
            id="actGV"
            cls="ready"
            title="Guideline value from tnreginet (no captcha)"
            icon={<path d="M7 4h10M7 9h10M9 4c5 0 5 10-1 10l7 6" />}
            onClick={() => openDialog("guideline")}
          >
            Guideline value
          </Tile>
          <Tile
            id="actPatta"
            cls="ready"
            title="Fetch Patta / Chitta (OTP)"
            icon={
              <>
                <path d="M7 3h7l4 4v14H7z" />
                <path d="M14 3v4h4M10 12h5M10 16h5" />
              </>
            }
            onClick={() => openDialog("eservices", { kind: "patta" })}
          >
            Patta / Chitta
          </Tile>
          <Tile
            id="actFMB"
            cls="ready"
            title="Fetch FMB sketch (OTP)"
            icon={
              <>
                <path d="M4 16 16 4l4 4L8 20z" />
                <path d="M8 12l2 2M11 9l2 2M14 6l2 2" />
              </>
            }
            onClick={() => openDialog("eservices", { kind: "fmb" })}
          >
            FMB sketch
          </Tile>
          <Tile
            id="actAReg"
            cls={ready(areg)}
            title="A-Register: private, government, temple or water-body land (OTP)"
            icon={
              <>
                <path d="M4 5h16v14H4z" />
                <path d="M4 9h16M9 9v10M12 13h5M12 16h5" />
              </>
            }
            onClick={() => openDialog("eservices", { kind: "areg" })}
          >
            <span id="actARegTxt">{areg.text}</span>
          </Tile>
          <Tile
            id="actTslr"
            cls="ready"
            title="TSLR extract for town / city land: Chennai, municipalities (OTP)"
            icon={
              <>
                <path d="M3 21h18M5 21V9l4-3v15M9 21V4h6v17M15 21V10h4v11" />
                <path d="M11 8h2M11 12h2M11 16h2" />
              </>
            }
            onClick={() => openDialog("tslr")}
          >
            TSLR (town)
          </Tile>
          <Tile
            id="actWaqf"
            cls={ready(waqf)}
            title="Is this survey in the Tamil Nadu Waqf Board's lands list? (captcha)"
            icon={<path d="M4 21h16M6 21V11a6 6 0 0 1 12 0v10M12 5V2M10 21v-5h4v5" />}
            onClick={() => openDialog("waqf")}
          >
            <span id="actWaqfTxt">{waqf.text}</span>
          </Tile>
          <Tile
            id="actEC"
            cls="ready"
            title="Fetch EC (captcha)"
            icon={
              <>
                <path d="M5 3h14v18H5z" />
                <path d="M9 8h6M9 12h6M9 16h3" />
              </>
            }
            onClick={() => openDialog("ec")}
          >
            EC
          </Tile>
          <Tile
            id="actLoan"
            cls={ready(loan)}
            title="Fetch the EC and check it for loans"
            icon={
              <>
                <circle cx="12" cy="12" r="8" />
                <path d="M9 9h6M9 12h6M11 9c3 0 3 6-2 6l5 3" />
              </>
            }
            onClick={() => openDialog("ec")}
          >
            <span id="actLoanTxt">{loan.text}</span>
          </Tile>
          {checkTile("rw", "actRW", <path d="M8 3 5 21M16 3l3 18M12 4v3M12 10v3M12 16v3" />, undefined, "Road widening")}
          {checkTile(
            "water",
            "actWater",
            <path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z" />,
            "Water bodies on or next to this survey (map check)",
            "Water body",
          )}
          {checkTile(
            "gw",
            "actGW",
            <path d="M4 8h16M12 8v12M9 17l3 3 3-3M7 4h10" />,
            "Groundwater depth from the nearest CGWB wells",
            "Groundwater",
          )}
          {checkTile(
            "power",
            "actPower",
            <path d="M12 2 8 22M12 2l4 20M7 7h10M6 12h12M9.5 17h5" />,
            "HT power lines over or near this survey (map check)",
            "HT power line",
          )}
          {checkTile(
            "burial",
            "actBurial",
            <path d="M12 3v18M7 8h10M5 21h14" />,
            "Burial ground on or near this survey (map check)",
            "Burial ground",
          )}
          {checkTile(
            "nearby",
            "actNearby",
            <>
              <circle cx="12" cy="10" r="3" />
              <path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z" />
            </>,
            "Schools, hospitals, transport, IT parks, landfills near this survey",
            "Nearby",
          )}
          {checkTile(
            "tasmac",
            "actTasmac",
            <>
              <path d="M10 2h4v4l2 3v12a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V9l2-3z" />
              <path d="M8 13h8" />
            </>,
            "Distance from this survey to the nearest TASMAC shops (map check)",
            "TASMAC shop",
          )}
          <Tile
            id="actUpload"
            cls="ready"
            title="Upload an EC or Patta you already have"
            icon={<path d="M12 16V4M6 9l6-6 6 6M5 20h14" />}
            onClick={() => openDialog("upload")}
          >
            Upload EC / Patta
          </Tile>
          <Tile
            id="actReport"
            cls="ready"
            title="Prepare the full land report"
            icon={
              <path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6" />
            }
            onClick={() => openReport()}
          >
            Land report
          </Tile>
        </div>
        <div className="note">
          Boundaries are an investigative aid, not legal proof. Area is computed from the digital boundary and may
          differ from the recorded extent.
        </div>
      </div>
    </div>
  );
}
