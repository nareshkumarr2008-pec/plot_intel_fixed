// HTTP to the Python backend: same-origin /api/* (Vite proxies it in development).

/** what people see when one of our own services does not answer */
export const UNAVAILABLE = "This service isn't available right now. Try again in a minute.";

// a server address: localhost, a bare IP such as 127.0.0.1, or a host with a port such as fetcher:8001
const SERVER_ADDRESS = /\b(?:localhost|\d{1,3}(?:\.\d{1,3}){3}|[a-z][\w-]*(?:\.[\w-]+)*:\d{4,5})\b/i;

/** the message itself, or UNAVAILABLE when it would show a server address to the person */
export const userText = (text) => (!text || SERVER_ADDRESS.test(String(text)) ? UNAVAILABLE : String(text));

/** FastAPI `detail` (string, validation list or object) as one readable line, never naming a server */
export function errorText(detail, status) {
  if (typeof detail === "string") return userText(detail);
  if (Array.isArray(detail))
    return userText(detail.map((x) => `${(x.loc || []).slice(-1)[0] || ""} ${x.msg || ""}`.trim()).join("; "));
  if (detail) return userText(JSON.stringify(detail));
  return status >= 500 || !status ? UNAVAILABLE : "Something went wrong. Try again in a minute.";
}

/** GET JSON; throws on a non-2xx answer. `signal` aborts the request. */
export async function getJSON(url, { signal } = {}) {
  const r = await fetch(url, { signal });
  if (!r.ok) {
    const j = await r.json().catch(() => ({}));
    throw new Error(errorText(j.detail, r.status));
  }
  return r.json();
}

/** Document-fetcher bridge (/api/docs/...): GET without `body`, POST JSON with it. Throws the server's detail. */
export async function api(path, body) {
  const r = await fetch(
    path,
    body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {},
  );
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(errorText(j.detail, r.status));
  return j;
}

/** true for the error a cancelled request rejects with */
export const isAbort = (e) => e?.name === "AbortError";

export const enc = encodeURIComponent;
