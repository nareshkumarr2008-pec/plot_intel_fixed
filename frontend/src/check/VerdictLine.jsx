// The verdict at the top of the report: the status chip with its word, then the one sentence.
import StatusChip from "../components/StatusChip.jsx";

export default function VerdictLine({ line }) {
  return (
    <div className={`verdict-line vl-${line.id}`}>
      <StatusChip status={line.status} />
      <p className="vl-text">{line.text}</p>
    </div>
  );
}
