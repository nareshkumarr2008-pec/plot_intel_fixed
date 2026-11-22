// The document dialog shell (was #docModal + open()/close()/busy()/err()/ok() in docs.js).
//
//   <Modal title="Patta / Chitta" busy={status.isBusy}> ...body... </Modal>
//
// While `busy`, every button / input / select inside the body is disabled (a <fieldset disabled>),
// matching the old busy() helper. Closing (X, backdrop) is "by user": it also stops a running
// land-report chain. Esc just closes (as before).
import { useEffect, useId, useMemo, useState } from "react";
import { useStore } from "../store/useStore.js";

export function Modal({ title, children, busy = false, wide = false }) {
  const titleId = useId();
  const closeByUser = () => useStore.getState().closeDialog({ byUser: true });
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && useStore.getState().closeDialog();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  return (
    <div
      id="docModal"
      style={{ display: "flex" }}
      onMouseDown={(e) => e.target === e.currentTarget && closeByUser()}
    >
      <div
        className="box"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        style={wide ? { width: 980 } : undefined}
      >
        <div className="hd">
          <b id={titleId}>{title}</b>
          <span
            id="docClose"
            role="button"
            tabIndex={0}
            aria-label="Close"
            onClick={closeByUser}
            onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && closeByUser()}
          >
            <svg className="ico" viewBox="0 0 24 24">
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </span>
        </div>
        <div id="docBody">
          <fieldset className="docfs" disabled={busy}>
            {children}
          </fieldset>
        </div>
      </div>
    </div>
  );
}

/**
 * Status line under a dialog (was #docStatus + busy()/err()/ok()).
 *   const st = useDocStatus();
 *   st.busy("Sending OTP…")  st.err(e.message)  st.ok("Patta read")  st.text("plain text")  st.clear()
 *   <DocStatus status={st} />        and give <Modal busy={st.isBusy}>
 */
export function useDocStatus() {
  const [s, set] = useState({ kind: "", msg: "" });
  return useMemo(
    () => ({
      ...s,
      isBusy: s.kind === "busy",
      busy: (msg) => set({ kind: "busy", msg: msg || "Working…" }),
      err: (msg) => set({ kind: "err", msg: String(msg) }),
      ok: (msg) => set({ kind: "ok", msg: String(msg) }),
      text: (msg) => set({ kind: "text", msg: String(msg) }),
      clear: () => set({ kind: "", msg: "" }),
    }),
    [s],
  );
}

export function DocStatus({ status, className = "" }) {
  const { kind, msg } = status;
  return (
    <div id="docStatus" className={`dstatus ${className}`.trim()} role="status">
      {kind === "busy" && (
        <>
          <span className="spin" /> {msg}
        </>
      )}
      {kind === "err" && <span className="derr">{msg}</span>}
      {kind === "ok" && <span className="dok">✓ {msg}</span>}
      {kind === "text" && msg}
    </div>
  );
}
