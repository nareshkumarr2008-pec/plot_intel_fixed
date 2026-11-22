// The fixed bottom-right "TNGIS GI Viewer" button (legacy setTngisBadge) plus the once-per-load login check
// (legacy tngisOnLoad, 800 ms after start). Shown only when the fetcher has a GI Viewer login configured.
import { useEffect } from "react";
import { api } from "../lib/api.js";
import { useStore } from "../store/useStore.js";
import { tngisOnLoad } from "./tngisLogic.js";

const style = {
  position: "fixed",
  right: 16,
  bottom: 16,
  zIndex: 50,
  padding: "8px 14px",
  border: "1px solid var(--line,#ccc)",
  background: "var(--surface,#fff)",
  color: "var(--ink,#111)",
  font: "13px/1.3 Helvetica,Arial,sans-serif",
  cursor: "pointer",
  boxShadow: "0 2px 8px rgba(0,0,0,.12)",
};

export default function TngisBadge() {
  const configured = useStore((s) => s.tngis.configured);
  const loggedIn = useStore((s) => s.tngis.loggedIn);

  useEffect(() => {
    let live = true;
    const t = setTimeout(() => {
      tngisOnLoad({
        api,
        setTngis: (patch) => live && useStore.getState().setTngis(patch),
        openLogin: () => live && useStore.getState().openDialog("tngis", { loginOnly: true }),
        storage: window.sessionStorage,
      });
    }, 800);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, []);

  if (!configured) return null;
  return (
    <button
      type="button"
      id="tngisBadge"
      data-on={loggedIn ? "1" : "0"}
      style={{ ...style, borderColor: loggedIn ? "var(--line,#ccc)" : "var(--blue,#2b4cdb)" }}
      onClick={() => {
        if (!loggedIn) useStore.getState().openDialog("tngis", { loginOnly: true });
      }}
    >
      {loggedIn ? "TNGIS GI Viewer: logged in ✓" : "Log in to TNGIS GI Viewer (Patta without OTP)"}
    </button>
  );
}
