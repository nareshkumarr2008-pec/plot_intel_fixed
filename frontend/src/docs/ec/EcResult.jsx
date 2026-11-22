// What the EC search ended with (#eResult): one of four views by result.kind.
import TooBigResult from "./TooBigResult.jsx";
import NilResult from "./NilResult.jsx";
import PdfResult from "./PdfResult.jsx";
import OtherResult from "./OtherResult.jsx";

export default function EcResult({ result, setFrom, st, goUpload }) {
  return (
    <div id="eResult">
      {result?.kind === "toobig" && <TooBigResult result={result} setFrom={setFrom} st={st} goUpload={goUpload} />}
      {result?.kind === "nil" && <NilResult result={result} />}
      {result?.kind === "pdf" && <PdfResult result={result} />}
      {result?.kind === "other" && <OtherResult result={result} />}
    </div>
  );
}
