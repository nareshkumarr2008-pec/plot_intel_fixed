// Whether the surveys of a multi-survey report form one block on the map: every survey touches another, and they lie
// in one village. Plots are compared in metres on a local flat projection, which is exact enough at plot scale.

const M_PER_DEG = 111320;
/** boundaries closer than this count as shared: digitised neighbours often leave a small gap or overlap */
export const TOUCH_M = 3;

const rings = (g) => (g?.type === "Polygon" ? g.coordinates : g?.type === "MultiPolygon" ? g.coordinates.flat() : []);

function segDist(px, py, ax, ay, bx, by) {
  const dx = bx - ax,
    dy = by - ay;
  const len = dx * dx + dy * dy;
  const t = len ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len)) : 0;
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function inside([x, y], ring) {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i],
      [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

const near = (from, to) =>
  from.some((ring) =>
    ring.some(([px, py]) =>
      to.some((r) => r.some((a, i) => i > 0 && segDist(px, py, r[i - 1][0], r[i - 1][1], a[0], a[1]) < TOUCH_M)),
    ),
  );

const box = (rs) => {
  const xs = rs.flat().map((v) => v[0]),
    ys = rs.flat().map((v) => v[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
};

/** true when two plots share a boundary or overlap (within TOUCH_M metres) */
export function touches(a, b) {
  const ra = rings(a?.geometry),
    rb = rings(b?.geometry);
  if (!ra.length || !rb.length) return false;
  const lat0 = (ra[0][0][1] * Math.PI) / 180;
  const kx = M_PER_DEG * Math.cos(lat0);
  const m = (rs) => rs.map((r) => r.map(([x, y]) => [x * kx, y * M_PER_DEG]));
  const A = m(ra),
    B = m(rb);
  const [a0, a1, a2, a3] = box(A),
    [b0, b1, b2, b3] = box(B);
  if (a0 > b2 + TOUCH_M || b0 > a2 + TOUCH_M || a1 > b3 + TOUCH_M || b1 > a3 + TOUCH_M) return false;
  return near(A, B) || near(B, A) || inside(A[0][0], B[0]) || inside(B[0][0], A[0]);
}

/**
 * { mapped: every plot has a map outline, apart: the plots not joined to the first one through touching plots,
 *   villages: the distinct village names }
 */
export function blockLayout(parcels) {
  const mapped = parcels.every((p) => rings(p.geometry).length);
  const joined = new Set(parcels.length ? [0] : []);
  for (let grew = true; grew; ) {
    grew = false;
    parcels.forEach((p, i) => {
      if (!joined.has(i) && [...joined].some((j) => touches(parcels[j], p))) {
        joined.add(i);
        grew = true;
      }
    });
  }
  return {
    mapped,
    apart: mapped ? parcels.filter((_, i) => !joined.has(i)) : [],
    villages: [...new Set(parcels.map((p) => p.village).filter(Boolean))],
  };
}
