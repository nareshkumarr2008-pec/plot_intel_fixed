// TNRERA registered projects and CMDA online planning permissions dialog.
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api.js";
import { fmtWhen } from "../lib/format.js";
import { useStore } from "../store/useStore.js";
import { Modal, useDocStatus, DocStatus } from "./Modal.jsx";
import { ParcelLine, checkFetcher } from "./shared.jsx";
import { cleanPlace, defaultQuery, parcelChips, reraCmdaFact, safeRegistryUrl, toCSV } from "./reraCmdaLogic.js";

const PAGE_SIZE = 10;
const EMPTY_FACTS = Object.freeze({});

function downloadCsv(name, text) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function RecordDetail({ r, onClose, onSaveMatch, savedId }) {
  if (!r) return null;
  const srcUrl = safeRegistryUrl(r.sourceUrl);
  const fields = [
    ["Category", r.kind],
    ["Registration / issue date", r.date],
    ["Record year", r.year],
    ["Status stated by source", r.status],
    ["Permit number", r.permit],
    ["Completion stated by source", r.completion],
  ].filter((x) => x[1]);

  return (
    <div id="rcDetail" className="loanbox" style={{ marginTop: 14 }}>
      <div className="drow" style={{ justifyContent: "space-between", alignItems: "flex-start", marginTop: 0 }}>
        <div>
          <div className="dhint" style={{ margin: "0 0 2px" }}>
            {r.authority} · OFFICIAL REGISTER MATCH
          </div>
          <b style={{ fontSize: 15 }}>{r.title}</b>
          <div className="dhint" style={{ margin: "2px 0 0" }}>
            {r.number}
          </div>
        </div>
        <div className="drow" style={{ margin: 0, gap: 8 }}>
          <button type="button" className="dbtn" onClick={() => onSaveMatch(r)}>
            {savedId === r.id ? "Saved to plot" : "Match to this plot"}
          </button>
          <button type="button" className="dbtn ghost" onClick={onClose}>
            Close details
          </button>
        </div>
      </div>

      <table className="dtab" style={{ marginTop: 10 }}>
        <tbody>
          {fields.map(([k, v]) => (
            <tr key={k}>
              <th>{k}</th>
              <td>{v}</td>
            </tr>
          ))}
          {r.promoter && (
            <tr>
              <th>Promoter</th>
              <td>{r.promoter}</td>
            </tr>
          )}
          {r.details && (
            <tr>
              <th>Project &amp; site details</th>
              <td>{r.details}</td>
            </tr>
          )}
          {r.approval && (
            <tr>
              <th>Approval details</th>
              <td>{r.approval}</td>
            </tr>
          )}
        </tbody>
      </table>

      <div style={{ marginTop: 10 }}>
        <div className="dhint" style={{ marginBottom: 6 }}>
          <b>Official documents:</b>{" "}
          {r.documents?.length ? (
            r.documents.map((d, i) => {
              const href = safeRegistryUrl(d.url);
              return href ? (
                <a
                  key={href + i}
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ marginRight: 12 }}
                >
                  {d.label}
                </a>
              ) : null;
            })
          ) : (
            <span>No document links were published in this row.</span>
          )}
        </div>
        <div className="dhint">
          Collected {fmtWhen(r.fetchedAt) || r.fetchedAt || "Not recorded"}.{" "}
          {r.authority === "RERA" && (
            <>
              Select year <b>{r.year}</b> on the official register to locate this row.{" "}
            </>
          )}
          {srcUrl && (
            <a href={srcUrl} target="_blank" rel="noopener noreferrer">
              Open official register
            </a>
          )}
        </div>
      </div>
    </div>
  );
}

export default function ReraCmdaDialog({ authority: initialAuthority = "RERA" }) {
  const [p] = useState(() => useStore.getState().parcel);
  const facts = useStore((s) => (p ? s.facts[p.id] ?? EMPTY_FACTS : EMPTY_FACTS));
  const st = useDocStatus();
  const authority = initialAuthority === "CMDA" ? "CMDA" : "RERA";
  const [query, setQuery] = useState(() => defaultQuery(authority, p));
  const [kind, setKind] = useState("");
  const [year, setYear] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [refreshInfo, setRefreshInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const started = useRef(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const runSearch = async ({
    auth = authority,
    q = query,
    k = kind,
    y = year,
    pg = 1,
    saveSearch = false,
  } = {}) => {
    setBusy(true);
    st.busy(`Searching ${auth} official register…`);
    try {
      await checkFetcher();
      const res = await api("/api/docs/rera-cmda/search", {
        authority: auth,
        query: q,
        kind: k,
        year: y,
        page: pg,
        page_size: PAGE_SIZE,
      });
      if (!alive.current) return;
      setData(res);
      setPage(res.page || pg);
      setSelected(null);
      if (saveSearch && p) {
        const key = auth === "CMDA" ? "cmda" : "rera";
        const prev = useStore.getState().getFacts(p)[key];
        if (!prev?.selected) {
          useStore.getState().setFact(
            p,
            key,
            reraCmdaFact(auth, { query: q, total: res.total, items: res.items }),
          );
        }
      }
      st.ok(`${res.total.toLocaleString("en-IN")} ${auth} record${res.total === 1 ? "" : "s"} found.`);
    } catch (e) {
      if (alive.current) st.err(e.message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  useEffect(() => {
    if (started.current || !p) return;
    started.current = true;
    const initQ = defaultQuery(authority, p);
    runSearch({ auth: authority, q: initQ, k: "", y: "", pg: 1, saveSearch: Boolean(initQ) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const savePlotResult = (record) => {
    if (!p) return;
    const key = authority === "CMDA" ? "cmda" : "rera";
    useStore.getState().setFact(
      p,
      key,
      reraCmdaFact(authority, {
        query,
        total: record ? 1 : 0,
        selected: record || null,
        items: data?.items || [],
      }),
    );
    st.ok(record ? `Saved ${record.number} to this plot.` : `Marked no matching ${authority} record for this plot.`);
  };

  const onExport = async () => {
    try {
      const res = await api("/api/docs/rera-cmda/export", { authority, query, kind, year, page: 1, page_size: 12 });
      downloadCsv(`${authority.toLowerCase()}-search-results.csv`, toCSV(res.items || []));
    } catch (e) {
      st.err(e.message);
    }
  };

  const pollStatus = async () => {
    if (!alive.current) return;
    try {
      const s = await api("/api/docs/rera-cmda/status");
      if (!alive.current) return;
      setRefreshInfo(s);
      if (s.running) {
        setTimeout(pollStatus, 2500);
      } else {
        runSearch({ auth: authority, q: query, k: kind, y: year, pg: 1 });
      }
    } catch (e) {
      if (alive.current) st.err(e.message);
    }
  };

  const onRefreshSources = async () => {
    try {
      const s = await api("/api/docs/rera-cmda/refresh", {});
      setRefreshInfo(s);
      setTimeout(pollStatus, 1500);
    } catch (e) {
      st.err(e.message);
    }
  };

  if (!p) return null;

  const isCmda = authority === "CMDA";
  const savedFact = facts[isCmda ? "cmda" : "rera"];
  const chips = parcelChips(authority, p, facts);
  const items = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const counts = data?.counts || refreshInfo?.counts || {};
  const sources = (refreshInfo?.sources || data?.sources || []).filter((s) => s.authority === authority);

  return (
    <Modal title={isCmda ? "CMDA approvals" : "RERA (TNRERA)"} busy={busy} wide>
      <ParcelLine p={p} />

      <div className="dhint">
        {isCmda
          ? `CMDA online lists (2025–2026${counts.CMDA != null ? `, ${counts.CMDA.toLocaleString("en-IN")} records` : ""}) index file/permit numbers (CMDA/PP/... or OL-...), not project names or survey locations.`
          : `Searches TNRERA online building & layout registrations (2024–2026${counts.RERA != null ? `, ${counts.RERA.toLocaleString("en-IN")} records` : ""}) by number, project name, promoter, survey or location.`}
      </div>

      {chips.length > 0 && (
        <div className="subpick-box" style={{ marginBottom: 10 }}>
          <div className="subpick-hd">Quick plot filters</div>
          <div className="subpick-list">
            {chips.map((c) => (
              <button
                key={c.label}
                type="button"
                className="subpick-btn"
                onClick={() => {
                  setQuery(c.query);
                  runSearch({ auth: authority, q: c.query, k: kind, y: year, pg: 1, saveSearch: true });
                }}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1fr) minmax(130px, 175px) minmax(95px, 120px)",
          gap: 10,
          alignItems: "end",
          margin: "12px 0",
        }}
      >
        <label>
          {isCmda ? "CMDA file or permit number" : "Registration no., project, promoter or village"}
          <input
            id="rcQ"
            type="text"
            autoComplete="off"
            placeholder={isCmda ? "e.g. OL-01520 or CMDA/PP/..." : "e.g. Singanallur 472 or Silver Oak"}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") runSearch({ pg: 1, saveSearch: true });
            }}
          />
        </label>
        <label>
          Category
          <select
            id="rcKind"
            autoComplete="off"
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              runSearch({ k: e.target.value, pg: 1 });
            }}
          >
            <option value="">All categories</option>
            {(data?.kinds || []).map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </label>
        <label>
          Year
          <select
            id="rcYear"
            autoComplete="off"
            value={year}
            onChange={(e) => {
              setYear(e.target.value);
              runSearch({ y: e.target.value, pg: 1 });
            }}
          >
            <option value="">All years</option>
            {(data?.years || []).map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="drow" style={{ gap: 10 }}>
        <button
          type="button"
          id="rcSearch"
          className="dbtn"
          onClick={() => runSearch({ pg: 1, saveSearch: true })}
        >
          Search
        </button>
        <button
          type="button"
          id="rcClear"
          className="dbtn ghost"
          onClick={() => {
            setQuery("");
            setKind("");
            setYear("");
            runSearch({ q: "", k: "", y: "", pg: 1 });
          }}
        >
          Clear
        </button>
        <button type="button" id="rcCsv" className="dbtn ghost" disabled={!total} onClick={onExport}>
          Export CSV
        </button>
        <button type="button" id="rcMarkNone" className="dbtn ghost" onClick={() => savePlotResult(null)}>
          Mark no match
        </button>
      </div>

      {savedFact?.selected && (
        <div className="loanbox good" style={{ padding: "8px 12px" }}>
          Saved plot match: <b>{savedFact.selected.number}</b> — {savedFact.selected.title}
        </div>
      )}

      {data && !busy && items.length === 0 && (
        <div className="subpick-box" style={{ marginTop: 10 }}>
          <div className="subpick-hd">
            No {authority} records matched{query ? ` “${query}”` : ""}
            {kind ? ` (${kind})` : ""}
            {year ? ` · ${year}` : ""}. A missing match only means no online entry matched this filter.
          </div>
          <div className="subpick-list">
            <button
              type="button"
              className="subpick-btn"
              onClick={() => {
                setQuery("");
                setKind("");
                setYear("");
                runSearch({ q: "", k: "", y: "", pg: 1 });
              }}
            >
              Show all {authority} records
            </button>
            {!isCmda && cleanPlace(p.district) && (
              <button
                type="button"
                className="subpick-btn"
                onClick={() => {
                  const d = cleanPlace(p.district);
                  setQuery(d);
                  setKind("");
                  setYear("");
                  runSearch({ q: d, k: "", y: "", pg: 1, saveSearch: true });
                }}
              >
                Search district: {cleanPlace(p.district)}
              </button>
            )}
          </div>
        </div>
      )}

      {items.length > 0 && (
        <>
          <table className="dtab" style={{ marginTop: 10 }}>
            <thead>
              <tr>
                <th>{isCmda ? "File / Permit no." : "Registration no."}</th>
                <th>{isCmda ? "Category" : "Project / Promoter"}</th>
                <th>{isCmda ? "Issued" : "Registered"}</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.id}>
                  <td>
                    <b>{r.number}</b>
                    {r.permit && (
                      <>
                        <br />
                        <small>{r.permit}</small>
                      </>
                    )}
                  </td>
                  <td>
                    <b>{isCmda ? r.kind : r.title}</b>
                    {r.promoter && (
                      <>
                        <br />
                        <small>{r.promoter.slice(0, 90)}{r.promoter.length > 90 ? "…" : ""}</small>
                      </>
                    )}
                  </td>
                  <td>{r.date || "Not stated"}</td>
                  <td>
                    <button
                      type="button"
                      className="linkbtn"
                      onClick={() => setSelected(r)}
                      style={{ marginRight: 8 }}
                    >
                      View
                    </button>
                    <button type="button" className="linkbtn" onClick={() => savePlotResult(r)}>
                      {savedFact?.selected?.id === r.id ? "Saved" : "Save"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="drow" style={{ justifyContent: "space-between", alignItems: "center" }}>
            <span className="dhint">
              Showing {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, total)} of {total.toLocaleString("en-IN")}
            </span>
            <div className="drow" style={{ margin: 0, gap: 8 }}>
              <button
                type="button"
                className="dbtn ghost"
                disabled={page <= 1}
                onClick={() => runSearch({ pg: page - 1 })}
              >
                Previous
              </button>
              <span className="dhint">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                className="dbtn ghost"
                disabled={page >= totalPages}
                onClick={() => runSearch({ pg: page + 1 })}
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}

      <RecordDetail
        r={selected}
        onClose={() => setSelected(null)}
        onSaveMatch={savePlotResult}
        savedId={savedFact?.selected?.id}
      />

      <details style={{ marginTop: 14 }}>
        <summary className="dhint" style={{ cursor: "pointer" }}>
          Sources &amp; live official refresh ({fmtWhen(data?.generated_at || refreshInfo?.generated_at) || "snapshot"})
        </summary>
        <div className="subpick-box" style={{ marginTop: 8 }}>
          <div className="dhint" style={{ marginTop: 0 }}>
            {data?.coverage || refreshInfo?.coverage}
          </div>
          <div className="drow" style={{ margin: "8px 0" }}>
            <button
              type="button"
              id="rcRefresh"
              className="dbtn ghost"
              disabled={Boolean(refreshInfo?.running)}
              onClick={onRefreshSources}
            >
              {refreshInfo?.running ? "Refreshing…" : "Refresh from official sources"}
            </button>
            {refreshInfo?.message && (
              <span className="dhint">
                {refreshInfo.message}
                {refreshInfo.error ? ` · ${refreshInfo.error}` : ""}
              </span>
            )}
          </div>
          {sources.length > 0 && (
            <table className="dtab">
              <tbody>
                {sources.map((s) => (
                  <tr key={s.id}>
                    <th>{s.label}</th>
                    <td>{s.state === "ok" ? `${s.count.toLocaleString("en-IN")} records` : `Error: ${s.error || "failed"}`}</td>
                    <td>{fmtWhen(s.fetchedAt) || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </details>

      <DocStatus status={st} />
    </Modal>
  );
}
