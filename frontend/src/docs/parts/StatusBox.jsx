// The #docStatus line with custom content (used where a dialog shows a message that DocStatus cannot).
export default function StatusBox({ children }) {
  return (
    <div id="docStatus" className="dstatus" role="status">
      {children}
    </div>
  );
}
