// Renders the one open dialog. Each dialog is a file `docs/<Name>Dialog.jsx` with a default export;
// the store's openDialog(kind, props) picks it from KINDS. Keyed by an open counter so re-opening a
// dialog starts it fresh (the old code rebuilt the modal HTML every time).
import { useStore } from "../store/useStore.js";

const files = import.meta.glob("./*Dialog.jsx", { eager: true });

export const KINDS = {
  ec: "EcDialog", //               EC + loan check (captcha)           props: forReport, parcel?, facts?
  eservices: "EservicesDialog", // Patta / FMB / A-Register (OTP)      props: kind: "patta"|"fmb"|"areg", forReport
  tslr: "TslrDialog", //           TSLR town land record (OTP)         props: forReport
  tngis: "TngisDialog", //         Patta + FMB + ULPIN from GI Viewer  props: loginOnly, forReport
  guideline: "GuidelineDialog", // guideline value (no captcha)        props: forReport
  waqf: "WaqfDialog", //           Waqf Board lands (captcha)          props: forReport
  upload: "UploadDialog", //       upload an EC / Patta PDF            props: fromHeader
  runReport: "RunReportDialog", // "Land report - what to fetch"
};

export default function DialogHost() {
  const dialog = useStore((s) => s.dialog);
  if (!dialog) return null;
  const Comp = files[`./${KINDS[dialog.kind]}.jsx`]?.default;
  if (!Comp) {
    console.warn(`No dialog component for kind "${dialog.kind}"`);
    return null;
  }
  return <Comp key={dialog.n} {...dialog.props} />;
}
