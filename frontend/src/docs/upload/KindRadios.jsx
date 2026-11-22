// Document type: detect automatically / EC / Patta.
const KINDS = [
  ["auto", "Detect automatically"],
  ["ec", "EC"],
  ["patta", "Patta / Chitta"],
];

export default function KindRadios({ kind, setKind }) {
  return (
    <div className="drow">
      <b>Document</b>
      {KINDS.map(([v, label]) => (
        <label key={v} className="inl">
          <input type="radio" name="uKind" value={v} checked={kind === v} onChange={() => setKind(v)} /> {label}
        </label>
      ))}
    </div>
  );
}
