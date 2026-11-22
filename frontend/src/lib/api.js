// All HTTP to the Python backend goes through here. Same-origin /api/* (Vite proxies it in dev).

/** GET JSON, throw on non-2xx. */
export async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}

/**
 * Call the document-fetcher bridge (/api/docs/...). GET when `body` is omitted, POST JSON otherwise.
 * Throws Error(message) with the server's `detail` text (FastAPI string / validation list / object).
 */
export async function api(path, body) {
  const r = await fetch(
    path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const j = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = j.detail;
    const msg =
      typeof d === "string"
        ? d
        : Array.isArray(d)
          ? d
              .map((x) =>
                `${(x.loc || []).slice(-1)[0] || ""} ${x.msg || ""}`.trim(),
              )
              .join("; ")
          : d
            ? JSON.stringify(d)
            : `HTTP ${r.status}`;
    throw new Error(msg);
  }
  return j;
}

export const enc = encodeURIComponent;
