/** Report reference, e.g. "LV-20260101-123" (legacy `rid`; the page shows rid.slice(3)). `now` is a Date. */
export const reportId = (p, now = new Date()) =>
  `LV-${now.toISOString().slice(0, 10).replace(/-/g, "")}-${p.geometry ? p.id : "DOC" + String(now.getTime()).slice(-5)}`;
