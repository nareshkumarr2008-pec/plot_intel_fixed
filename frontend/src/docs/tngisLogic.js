// Pure pieces of the TNGIS GI Viewer step.
import { enc } from "../lib/api.js";

/** link to a file the GI Viewer lookup saved on our server ("" when there is none) */
export const fileUrl = (f) => (f && f.file ? `/api/docs/tngis/file/${enc(f.file)}` : "");

/**
 * What a successful /api/docs/tngis/lookup puts into the plot's facts:
 * {patta, fmb?, tngis}. `fmb` is only present when the lookup returned the FMB sketch.
 */
export function tngisFacts(r, when = new Date().toISOString()) {
  const info = r.info || {};
  const rows = r.owners || [];
  const head = (rows[0] || []).map((c) => String(c).toLowerCase());
  const oc = head.findIndex((c) => /owner|உரிமையாளர்/.test(c));
  const names = rows
    .slice(oc >= 0 ? 1 : 0)
    .map((rw) => rw[oc >= 0 ? oc : 1])
    .filter(Boolean);
  const fields = {};
  if (names.length) fields["Owner(s)"] = names.join("; ");
  (r.land_details_rows || []).forEach((rw) => {
    if (rw.length === 2 && rw[0] && rw[1]) fields[rw[0]] = rw[1];
  });
  if (info.ulpin) fields["ULPIN"] = info.ulpin;
  const out = {
    patta: {
      source: "tngis",
      when,
      fields,
      rows,
      surveys: info.survey
        ? [info.survey + (info.subdiv && info.subdiv !== "-" ? "/" + info.subdiv : "")]
        : [],
      view_url: fileUrl(r.patta_view),
    },
  };
  if (r.fmb) out.fmb = { when, pdf_url: fileUrl(r.fmb), source: "tngis" };
  out.tngis = {
    when,
    info,
    guideline: r.guideline_text || "",
    land: r.land || {},
    land_details: r.land_details_rows || [],
    facilities: r.facilities || null,
  };
  return out;
}

/**
 * The "are we logged in to the GI Viewer?" check made once after the app loads. It only sets the badge:
 * the login captcha is asked when a Patta / FMB lookup or the land report needs it, never on load.
 * Returns "off" (not configured / fetcher not running), "in" or "out".
 */
export async function tngisOnLoad({ api, setTngis }) {
  try {
    const st = await api("/api/docs/tngis/status");
    if (!st.configured) return "off"; // no GI Viewer login in .env: stay quiet
    setTngis({ configured: true, loggedIn: !!st.logged_in });
    return st.logged_in ? "in" : "out";
  } catch {
    return "off"; // fetcher not running: nothing to show
  }
}

/** Sign out of the GI Viewer session and clear the signed-in badge state. */
export async function logoutTngis({ api, setTngis }) {
  try {
    await api("/api/docs/tngis/logout", {});
  } catch {
    /* ignore network/logout errors so UI still clears */
  }
  setTngis({ configured: true, loggedIn: false });
}
