// rows: [[key, value], ...]; rows whose value is undefined / "" are dropped (as the legacy did)
export function Kv({ rows }) {
  return (
    <dl className="kv">
      {rows
        .filter((r) => r[1] !== undefined && r[1] !== "" && r[1] !== null && r[1] !== false)
        .map(([k, v], i) => (
          <div key={i}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
    </dl>
  );
}
