// Shared header/topbar buttons for Tamil Nilam – GI Viewer sign-in and sign-out.
import { useRef, useState } from "react";
import { api } from "../lib/api.js";
import { openLoginPage } from "../lib/route.js";
import { useStore } from "../store/useStore.js";
import { logoutTngis } from "../docs/tngisLogic.js";

export default function TngisAccountButtons({
  loginId,
  logoutId,
  loginClassName,
  logoutClassName,
  loginText = "Login / GI Viewer",
}) {
  const loggedIn = useStore((s) => s.tngis.loggedIn);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);

  const onLogout = async () => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      await logoutTngis({ api, setTngis: useStore.getState().setTngis });
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  return (
    <>
      {!busy && (
        <button
          type="button"
          className={loginClassName}
          id={loginId}
          title={loggedIn ? "Manage Tamil Nilam – GI Viewer account" : "Open the Tamil Nilam – GI Viewer login page"}
          onClick={openLoginPage}
        >
          {loggedIn ? "GI Viewer: Signed in" : loginText}
        </button>
      )}
      {loggedIn && (
        <button
          type="button"
          className={logoutClassName}
          id={logoutId}
          disabled={busy}
          title="Sign out of Tamil Nilam – GI Viewer"
          onClick={onLogout}
        >
          {busy ? "Logging out…" : "Log out"}
        </button>
      )}
    </>
  );
}
