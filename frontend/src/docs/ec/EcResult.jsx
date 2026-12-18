// What the EC search ended with (#eResult): one of four views by result.kind, after the parent surveys the
// portal searched together with this one.
import TooBigResult from "./TooBigResult.jsx";
import NilResult from "./NilResult.jsx";
import PdfResult from "./PdfResult.jsx";
import OtherResult from "./OtherResult.jsx";

export default function EcResult({ result, setFrom, withoutParents, st, goUpload }) {
  return (
    <div id="eResult">
      {result?.joint?.length > 1 ? (
        <div className="dhint" id="eJointDone">
          One EC for S.No. {result.joint.join(", ")}
        </div>
      ) : null}
      {result?.parents?.length ? (
        <div className="dhint" id="eParents">
          Searched with parent surveys {result.parents.join(", ")}
        </div>
      ) : null}
      {result?.kind === "toobig" && (
        <TooBigResult result={result} setFrom={setFrom} withoutParents={withoutParents} st={st} goUpload={goUpload} />
      )}
      {result?.kind === "nil" && <NilResult result={result} />}
      {result?.kind === "pdf" && <PdfResult result={result} />}
      {result?.kind === "other" && <OtherResult result={result} />}
    </div>
  );
}
