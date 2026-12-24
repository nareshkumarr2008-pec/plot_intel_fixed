// Result blocks of the TNGIS GI Viewer, guideline value and Waqf dialogs.
import { Fragment } from "react";
import { TONE } from "../lib/status.js";
import { useStore } from "../store/useStore.js";
import { docLabel } from "../lib/download.js";
import { AREG_TXT, aregTone } from "./tiles.js";
import { restrictedLabels } from "./eservices.logic.js";
import { extractLandTypeLabel, extractPattaFields } from "./pattaExtract.js";
import { fileUrl } from "./tngisLogic.js";
import SaveButton from "./parts/SaveButton.jsx";

const openGuidelineDialog = () => useStore.getState().openDialog("guideline", {});
const openEservicesPatta = () => useStore.getState().openDialog("eservices", { kind: "patta" });

export const ESERVICES_HOME_URL = "https://eservices.tn.gov.in/";
export const ESERVICES_PATTA_URL = "https://eservices.tn.gov.in/login/ViewChitta.html";

/** Shown whenever Patta or FMB is unavailable from TNGIS, directing users to eservices.tn.gov.in + Patta link. */
export function EservicesFallbackPrompt({ title, onOpenEservices, onUpload }) {
  return (
    <div className="rprun" id="tngisEservicesFallback" style={{ marginTop: 10 }}>
      <b>{title}</b>
      <div className="dhint" style={{ marginTop: 4 }}>
        Please go to the official Tamil Nadu e-Services portal or Patta page below to fetch and download it:
      </div>
      <div className="ecbtns">
        <a className="dbtn" id="tngisEservicesPortalLink" href={ESERVICES_HOME_URL} target="_blank" rel="noreferrer">
          Open eservices.tn.gov.in
        </a>
        <a
          className="dbtn ghost"
          id="tngisEservicesPattaLink"
          href={ESERVICES_PATTA_URL}
          target="_blank"
          rel="noreferrer"
        >
          View Patta / Chitta link
        </a>
        {onOpenEservices && (
          <button type="button" className="dbtn ghost" id="tngisEservicesHelper" onClick={onOpenEservices}>
            Upload / Guided Patta flow
          </button>
        )}
        {onUpload && (
          <button type="button" className="dbtn link" id="gUp" onClick={onUpload}>
            Upload EC / Patta
          </button>
        )}
      </div>
    </div>
  );
}

/** `p` (the plot) names the downloaded files */
export function TngisResult({ r, p, statusError = "", onOpenEservices = openEservicesPatta }) {
  const i = r.info || {};
  const mismatch = !!i.survey_mismatch;
  const plot = { ...p, subdiv: !mismatch && i.subdiv && i.subdiv !== "-" ? i.subdiv : p?.subdiv };
  const rows = mismatch
    ? []
    : [
        ["ULPIN", i.ulpin],
        ["Survey / sub-division", (i.survey || "") + (i.subdiv ? " / " + i.subdiv : "")],
        ["Village", (i.village || "") + (i.village_ta ? " · " + i.village_ta : "")],
        ["Village LGD code", i.lgd],
      ].filter((x) => x[1]);
  const ow = r.owners || [];
  const details = r.land_details_rows || [];
  const fac = Object.entries(r.facilities || {}).filter(([, v]) => v.length);
  const rk = String(r.record_kind || "").toLowerCase();
  const pattaFields = rk === "patta" ? extractPattaFields({ info: i, owners: ow, landDetailsRows: details, fields: r.fields, rows: r.rows }) : [];
  const landTypeLabel = rk === "areg" ? extractLandTypeLabel({ land: r.land || {}, landDetailsRows: details, fields: r.fields, rows: r.rows }) : "";
  const missingPatta = !!r.patta_error || (rk !== "fmb" && rk !== "areg" && !r.patta_view && !ow.length && !pattaFields.length);
  const missingFmb = !!r.fmb_error || ((rk === "fmb" || !rk || rk === "combined") && !r.fmb);
  const fallbackTitle =
    missingPatta && missingFmb
      ? "Patta and FMB sketch could not be fetched from the GI Viewer."
      : missingFmb
        ? "FMB sketch could not be fetched from the GI Viewer."
        : "Patta / Chitta could not be fetched from the GI Viewer.";

  if (rk === "patta") {
    return (
      <>
        {mismatch && !r.patta_error && (
          <div className="dstatus">
            <span className="derr">
              The GI Viewer opened survey {i.survey}, not the one on the map. Check that this is the right plot.
            </span>
          </div>
        )}
        {pattaFields.length > 0 ? (
          <table className="dtab">
            <tbody>
              {pattaFields.map(([k, v]) => (
                <tr key={k}>
                  <th>{k}</th>
                  <td>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : ow.length > 0 ? (
          <table className="dtab">
            <tbody>
              {ow.map((rw, n) => (
                <tr key={n}>
                  {rw.map((c, k) => (n === 0 ? <th key={k}>{c}</th> : <td key={k}>{c}</td>))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          r.patta_error &&
          r.patta_error !== statusError && (
            <div className="dstatus">
              <span className="derr">{r.patta_error}</span>
            </div>
          )
        )}
        <div className="ecbtns">
          {r.patta_view && (
            <>
              <SaveButton url={fileUrl(r.patta_view)} label={docLabel("Patta", plot)}>
                Download Patta / Chitta
              </SaveButton>
              <a className="dbtn link" href={fileUrl(r.patta_view)} target="_blank" rel="noreferrer">
                Open in new tab
              </a>
            </>
          )}
        </div>
        {missingPatta && <EservicesFallbackPrompt title={fallbackTitle} onOpenEservices={onOpenEservices} />}
        <div className="dhint">
          Owner details are shown for this request only. Confirm them against the official extract before acting.
        </div>
      </>
    );
  }

  if (rk === "areg") {
    const L = r.land || {};
    const labels = L.labels || [];
    const hasVerdict = !!L.verdict || !!landTypeLabel;
    return (
      <>
        {mismatch && !r.patta_error && (
          <div className="dstatus">
            <span className="derr">
              The GI Viewer opened survey {i.survey}, not the one on the map. Check that this is the right plot.
            </span>
          </div>
        )}
        {hasVerdict ? (
          <div className={`loanbox ${L.verdict === "restricted" ? TONE.adverse : L.verdict === "private" ? TONE.clear : aregTone(L.verdict)}`}>
            <b>
              {L.verdict === "restricted"
                ? `Flag: ${restrictedLabels(L).join(", ") || landTypeLabel || "Restricted land"}`
                : L.verdict === "private"
                  ? "Private (ryotwari) land"
                  : landTypeLabel || AREG_TXT[L.verdict] || "Land type unclear"}
            </b>
            {landTypeLabel && (
              <div className="m">
                Land type: <b>{landTypeLabel}</b>
              </div>
            )}
            {labels.length > 0 && <div className="m">{labels.join(", ")}</div>}
          </div>
        ) : (
          r.patta_error !== statusError && (
            <div className="dstatus">
              <span className="derr">{r.patta_error || "Land type could not be read from the GI Viewer."}</span>
            </div>
          )
        )}
        {!hasVerdict && <EservicesFallbackPrompt title="Land type could not be fetched from the GI Viewer." onOpenEservices={onOpenEservices} />}
      </>
    );
  }

  return (
    <>
      {rows.length > 0 && (
        <table className="dtab">
          <tbody>
            {rows.map(([k, v]) => (
              <tr key={k}>
                <th>{k}</th>
                <td>{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {mismatch && !r.patta_error && (
        <div className="dstatus">
          <span className="derr">
            The GI Viewer opened survey {i.survey}, not the one on the map. Check that this is the right plot.
          </span>
        </div>
      )}
      {ow.length ? (
        <table className="dtab">
          <tbody>
            {ow.map((rw, n) => (
              <tr key={n}>
                {rw.map((c, k) => (n === 0 ? <th key={k}>{c}</th> : <td key={k}>{c}</td>))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        r.patta_error &&
        r.patta_error !== statusError && (
          <div className="dstatus">
            <span className="derr">{r.patta_error}</span>
          </div>
        )
      )}
      {details.length > 0 && (
        <table className="dtab">
          <tbody>
            {details.map((rw, n) => (
              <tr key={n}>
                {rw.map((c, k) => (
                  <td key={k}>{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {r.guideline_text ? (
        <div className="dhint">
          <b>Guideline value:</b> {r.guideline_text.replace(/\s+/g, " ").slice(0, 300)}
        </div>
      ) : (
        !mismatch &&
        r.guideline_error && (
          <div className="dhint">
            Guideline value: {r.guideline_error}{" "}
            <button type="button" className="linkbtn" onClick={openGuidelineDialog}>
              Get it from tnreginet instead
            </button>
          </div>
        )
      )}
      {r.guideline_file && (
        <a className="dbtn link" href={fileUrl(r.guideline_file)} target="_blank" rel="noreferrer">
          Guideline value (file)
        </a>
      )}
      {fac.length ? (
        <details open>
          <summary>
            Nearby government facilities ({fac.length} {fac.length === 1 ? "category" : "categories"},{" "}
            {fac.reduce((n, [, v]) => n + v.length, 0)} places)
          </summary>
          <table className="dtab">
            <tbody>
              {fac.map(([k, v]) => (
                <tr key={k}>
                  <th>{k}</th>
                  <td>
                    {v.map((x, n) => (
                      <Fragment key={n}>
                        {n > 0 && <br />}
                        {n + 1}. {x.name} · <b>{x.km} km</b>
                      </Fragment>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      ) : (
        r.facilities_error && <div className="dhint">{r.facilities_error}</div>
      )}
      {!r.fmb && r.fmb_error && r.fmb_error !== statusError && (
        <div className="dstatus">
          <span className="derr">{r.fmb_error}</span>
        </div>
      )}
      <div className="ecbtns">
        {r.patta_view && (
          <>
            <SaveButton url={fileUrl(r.patta_view)} label={docLabel("Patta", plot)}>
              Download Patta / Chitta
            </SaveButton>
            <a className="dbtn link" href={fileUrl(r.patta_view)} target="_blank" rel="noreferrer">
              Open in new tab
            </a>
          </>
        )}
        {r.fmb && (
          <SaveButton url={fileUrl(r.fmb)} label={docLabel("FMB sketch", plot)} className="dbtn link">
            Download FMB sketch
          </SaveButton>
        )}
      </div>
      {(missingPatta || missingFmb) && (
        <EservicesFallbackPrompt title={fallbackTitle} onOpenEservices={onOpenEservices} />
      )}
      <div className="dhint">
        Owner details are shown for this request only. Confirm them against the official extract before acting.
      </div>
    </>
  );
}

export function GuidelineResult({ r }) {
  if (!r || r.status !== "success") return <div className="dhint">{r?.message || "No guideline value found."}</div>;
  const b = r.best || {};
  const rows = r.rows || [];
  const isStreet = r.match_type === "street";
  return (
    <>
      <table className="dtab">
        <tbody>
          <tr>
            <th>{isStreet ? "Street / locality" : "Survey / sub-div"}</th>
            <td>
              {b.survey}
              {!isStreet && !r.exact_subdiv && (
                <>
                  {" "}
                  <small>(closest row; the sub-division is not listed separately)</small>
                </>
              )}
              {isStreet && (
                <>
                  {" "}
                  <small>(street-level rate for urban plot)</small>
                </>
              )}
            </td>
          </tr>
          <tr>
            <th>Guideline value</th>
            <td>
              {b.value_british}
              {b.value_metric ? " · " + b.value_metric : ""}
            </td>
          </tr>
          <tr>
            <th>Land classification</th>
            <td>{b.classification}</td>
          </tr>
          <tr>
            <th>Effective from</th>
            <td>{b.effective_from}</td>
          </tr>
          <tr>
            <th>Registration office</th>
            <td>
              {r.place?.sro} SRO · {r.place?.reg_village}
            </td>
          </tr>
        </tbody>
      </table>
      {rows.length > 1 && (
        <details>
          <summary>
            All {rows.length} rows for survey {b.survey?.split("/")[0]}
          </summary>
          <table className="dtab">
            <tbody>
              {rows.map((x, n) => (
                <tr key={n}>
                  <td>{x.survey}</td>
                  <td>{x.value_british}</td>
                  <td>{x.classification}</td>
                  <td>{x.effective_from}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </>
  );
}

function WaqfTable({ list }) {
  return (
    <table className="dtab">
      <tbody>
        <tr>
          <th>Waqf institution</th>
          <th>Village / town</th>
          <th>Survey</th>
          <th>Extent</th>
          <th></th>
        </tr>
        {(list || []).map((m, n) => (
          <tr key={n}>
            <td>
              {m.waqf_name_en || m.waqf_name}
              <br />
              <small>ID {m.waqf_id}</small>
            </td>
            <td>{m.village || m.town}</td>
            <td>
              {m.survey}
              {m.subdiv ? "/" + m.subdiv : ""}
            </td>
            <td>{m.extent}</td>
            <td>{m.why || ""}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function WaqfResult({ r }) {
  const scope = `${r.institutions_checked} of ${r.institutions_found} Waqf ${r.institutions_found === 1 ? "institution" : "institutions"} in this ${r.scope} checked, ${r.land_rows_read} land entries read`;
  if (r.status === "waqf")
    return (
      <>
        <div className={`loanbox ${TONE.adverse}`}>
          <b>This survey is listed as Waqf land</b>
          <div className="m">{scope}. Waqf land cannot be sold; confirm with the Waqf Board.</div>
        </div>
        <WaqfTable list={r.matches} />
      </>
    );
  if (r.status === "check")
    return (
      <>
        <div className={`loanbox ${TONE.confirm}`}>
          <b>Possible match: confirm with the Waqf Board</b>
          <div className="m">{scope}.</div>
        </div>
        <WaqfTable list={r.check} />
      </>
    );
  return (
    <div className={`loanbox ${TONE.clear}`}>
      <b>Not in the Waqf Lands List</b>
      <div className="m">
        {scope}. No entry for survey {r.searched?.survey_no} in {r.searched?.village}.
        {r.capped ? " The list was long, so only the first institutions were checked." : ""}
      </div>
    </div>
  );
}
