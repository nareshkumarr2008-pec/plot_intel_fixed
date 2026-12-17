// Status line with markup: rich = {kind: "otp", who, r} | {kind: "subdivs", survey, list} | {kind: "next", text} | {kind: "urban", taluk, msg, onOpen}.
import StatusBox from "../parts/StatusBox.jsx";
import OtpNotice from "./OtpNotice.jsx";
import SubdivPicker from "./SubdivPicker.jsx";

export default function RichStatus({ rich, onPickSub }) {
  return (
    <StatusBox>
      {rich.kind === "otp" && <OtpNotice who={rich.who} r={rich.r} />}
      {rich.kind === "subdivs" && <SubdivPicker survey={rich.survey} list={rich.list} onPick={onPickSub} />}
      {rich.kind === "next" && <span className="dok">{rich.text}</span>}
      {rich.kind === "urban" && (
        <div>
          <div className="dnote">
            {rich.msg ||
              `${rich.taluk || "This Chennai"} taluk is an urban Town Survey area. eservices.tn.gov.in's Rural / Natham Patta, FMB and A-Register forms only cover Chennai's outer taluks (Alandur, Madhavaram, Maduravoyal, Sholinganallur, Thiruvottiyur).`}
          </div>
          <div className="ecbtns" style={{ marginTop: 8 }}>
            <button type="button" className="dbtn" onClick={() => rich.onOpen?.("tslr")}>
              Open TSLR (town)
            </button>
            <button type="button" className="dbtn ghost" onClick={() => rich.onOpen?.("tngis")}>
              Open Patta + FMB (TNGIS)
            </button>
          </div>
        </div>
      )}
    </StatusBox>
  );
}
