import { useStore } from "../store/useStore.js";

export default function Footer() {
  const coords = useStore((s) => s.coords);
  const status = useStore((s) => s.status);
  const meta = useStore((s) => s.meta);
  const src =
    meta === false
      ? "⚠ API not reachable — run: python3 backend/server.py"
      : meta
        ? `Data: ${meta.source} · ${meta.parcels.toLocaleString()} survey parcels · ${meta.villages} villages`
        : "";
  return (
    <footer>
      <span id="coords">{coords}</span>
      <span id="srcName">{src}</span>
      <span id="status">{status}</span>
    </footer>
  );
}
