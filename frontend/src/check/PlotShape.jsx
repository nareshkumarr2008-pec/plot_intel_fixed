// The plot's outline from its survey polygon, drawn in a small square (no fetch: the neighbours are left out).

/** SVG path of the outer ring of a GeoJSON Polygon or the largest MultiPolygon part, fitted into a size x size box */
export function shapePath(geometry, size = 96, pad = 6) {
  const rings =
    geometry?.type === "Polygon"
      ? [geometry.coordinates?.[0]]
      : geometry?.type === "MultiPolygon"
        ? geometry.coordinates.map((poly) => poly[0])
        : [];
  const ring = rings.filter((r) => r?.length > 2).sort((a, b) => b.length - a.length)[0];
  if (!ring) return "";
  const lat0 = (ring.reduce((a, [, y]) => a + y, 0) / ring.length) * (Math.PI / 180);
  const pts = ring.map(([x, y]) => [x * Math.cos(lat0), y]);
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const span = Math.max(maxX - minX, maxY - minY) || 1;
  const k = (size - 2 * pad) / span;
  const ox = pad + (size - 2 * pad - (maxX - minX) * k) / 2;
  const oy = pad + (size - 2 * pad - (maxY - minY) * k) / 2;
  const at = ([x, y]) => `${(ox + (x - minX) * k).toFixed(1)} ${(oy + (maxY - y) * k).toFixed(1)}`;
  return `M${pts.map(at).join(" L")} Z`;
}

export default function PlotShape({ geometry }) {
  const d = shapePath(geometry);
  return (
    <svg className="plot-shape" viewBox="0 0 96 96" aria-hidden="true">
      {d && <path d={d} />}
    </svg>
  );
}
