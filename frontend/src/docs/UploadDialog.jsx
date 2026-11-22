// Upload an EC or Patta (legacy openUpload / applyUpload / chooseVillage / docOnlyReport).
// Opened from the plot panel (plot already chosen) or the top bar (props.fromHeader: no plot yet - the village
// and survey are read from the document and the plot is found on the map).
// The flow (and the hand-over to the EC dialog) is in ./upload/useUploadFlow.js.
import { Modal, DocStatus } from "./Modal.jsx";
import { ParcelLine } from "./shared.jsx";
import StatusBox from "./parts/StatusBox.jsx";
import { useUploadFlow } from "./upload/useUploadFlow.js";
import KindRadios from "./upload/KindRadios.jsx";
import DocDropZone from "./upload/DocDropZone.jsx";
import ChooseVillage from "./upload/ChooseVillage.jsx";
import UploadResult from "./upload/UploadResult.jsx";

export default function UploadDialog({ fromHeader = false }) {
  const u = useUploadFlow(fromHeader);
  const { st, file, find, result } = u;
  const p0 = fromHeader ? null : u.plot.current;
  return (
    <Modal title="Upload an EC or Patta" busy={st.isBusy}>
      {p0 ? (
        <ParcelLine p={p0} />
      ) : (
        <div className="dparcel">
          No plot selected. PlotChoice will read the village and survey number from the document and find the plot
          on the map.
        </div>
      )}
      <p className="dhint">
        Upload the EC PDF (from tnreginet.gov.in) or the Patta (from eservices.tn.gov.in). PlotChoice reads it,
        finds loans in an EC, checks the survey number, and prepares the land report with an AI summary.
      </p>
      <KindRadios kind={u.kind} setKind={u.setKind} />
      <DocDropZone onPick={u.pick} />
      <div className="dhint" id="uName">
        {file ? `${file.name} · ${(file.size / 1024).toFixed(0)} KB` : ""}
      </div>
      <button type="button" className="dbtn" id="uGo" disabled={!file} onClick={u.upload}>
        Upload and read
      </button>
      {u.autoMsg ? (
        <StatusBox>
          <span className="dok">{u.autoMsg}</span>
        </StatusBox>
      ) : (
        <DocStatus status={st} />
      )}
      <div id="uFind">
        {find && (
          <ChooseVillage
            key={find.r.filename + find.doc.village + find.doc.survey}
            find={find}
            st={st}
            mounted={u.mounted}
            onDocOnly={() => u.docOnlyReport(find.doc, find.r)}
            onFound={(parcel) => {
              u.setFind(null);
              u.applyUpload(
                parcel,
                find.r,
                `Plot: survey ${parcel.survey_no}, ${parcel.village} (${parcel.taluk}, ${parcel.district}).`,
              );
            }}
            onPlot={(parcel) => (u.plot.current = parcel)}
          />
        )}
      </div>
      <div id="uResult">{result && <UploadResult res={result} onFetchEC={u.goEC} />}</div>
    </Modal>
  );
}
