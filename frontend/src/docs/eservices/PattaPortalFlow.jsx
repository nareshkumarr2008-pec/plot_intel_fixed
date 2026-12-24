// Patta / Chitta via eservices.tn.gov.in in the user's normal browser + inline PDF upload.
// eservices.tn.gov.in blocks automated browsers (Cap), so the user opens the portal in a regular tab,
// completes human verification / OTP, downloads the Patta PDF, and drops it here.
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api.js";
import { useStore } from "../../store/useStore.js";
import { Modal, DocStatus, useDocStatus } from "../Modal.jsx";
import { ParcelLine } from "../shared.jsx";
import { advance } from "../chain.js";
import { isCoreChennaiUrban } from "../eservices.logic.js";
import { factsFromUpload } from "../uploadLogic.js";
import { readB64 } from "../upload/readB64.js";
import DocDropZone from "../upload/DocDropZone.jsx";
import PattaUploadResult from "../upload/PattaUploadResult.jsx";
import EservicesLocation from "./EservicesLocation.jsx";
import EservicesRunBanner from "./EservicesRunBanner.jsx";
import RichStatus from "./RichStatus.jsx";

const ESERVICES_PORTAL_URL = "https://eservices.tn.gov.in/";
const MAX_BYTES = 15 * 1024 * 1024;

export default function PattaPortalFlow({ p, forReport = false }) {
  const chain = useStore((s) => s.chain);
  const st = useDocStatus();
  const mounted = useRef(true);
  const timer = useRef(null);
  const [copied, setCopied] = useState(false);
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      clearTimeout(timer.current);
    };
  }, []);

  if (!p) return null;
  const urbanOnly = isCoreChennaiUrban(p);
  const openDialog = (target, props = {}) =>
    useStore.getState().openDialog(target, { ...(forReport ? { forReport: true } : {}), ...props });

  const copyDetails = async () => {
    const lines = [
      `District: ${p.district || ""}`,
      `Taluk: ${p.taluk || ""}`,
      `Village: ${p.village || ""}`,
      `Survey No: ${p.survey_no || ""}`,
      p.subdiv ? `Sub-division: ${p.subdiv}` : "",
    ]
      .filter(Boolean)
      .join(" | ");
    try {
      await navigator.clipboard?.writeText(lines);
      if (mounted.current) {
        setCopied(true);
        setTimeout(() => mounted.current && setCopied(false), 1800);
      }
    } catch {
      st.info(lines);
    }
  };

  const uploadFile = async (picked) => {
    if (!picked) return;
    setFile(picked);
    if (picked.size > MAX_BYTES) return st.err("The file is larger than 15 MB.");
    setResult(null);
    st.busy(`Reading ${picked.name}…`);
    try {
      const r = await api("/api/docs/upload/file", {
        kind: "patta",
        filename: picked.name,
        data_base64: await readB64(picked),
      });
      if (!mounted.current) return;
      const store = useStore.getState();
      store.setFact(p, factsFromUpload(r, p));
      const F = store.getFacts(p);
      setResult({ p, r, hasEC: !!(F.ec && F.loans) });
      st.ok(`Patta read from ${r.filename}`);
      if (forReport && store.chain) {
        clearTimeout(timer.current);
        timer.current = setTimeout(() => mounted.current && advance(), 900);
      }
    } catch (e) {
      if (mounted.current) st.err(e.message);
    }
  };

  const goEC = () => {
    useStore.getState().closeDialog({ byUser: true });
    useStore.getState().openDialog("ec", { forReport: true });
  };

  return (
    <Modal title="Patta / Chitta" busy={st.isBusy}>
      <ParcelLine p={p} />
      <EservicesLocation p={p} manual />
      {forReport && <EservicesRunBanner chain={chain} isAreg={false} />}
      {urbanOnly ? (
        <RichStatus
          rich={{
            kind: "urban",
            taluk: p.taluk,
            onOpen: (target) => openDialog(target),
          }}
        />
      ) : (
        <>
          <div className="dhint">
            <code>eservices.tn.gov.in</code> blocks automated browsers (Cap). Open it in your normal browser, complete{" "}
            <b>&ldquo;I&rsquo;m a human&rdquo;</b> and OTP, download the Patta PDF, and upload it below.
          </div>
          <div className="drow">
            <a className="dbtn" id="pOpenPortal" href={ESERVICES_PORTAL_URL} target="_blank" rel="noreferrer">
              Open eservices.tn.gov.in
            </a>
            <button type="button" className="dbtn ghost" id="pCopyDetails" onClick={copyDetails}>
              {copied ? "Copied!" : "Copy plot details"}
            </button>
            <button
              type="button"
              className="dbtn ghost"
              id="pOpenTngis"
              onClick={() => openDialog("tngis", { recordKind: "patta" })}
            >
              Or use TNGIS
            </button>
          </div>
          <DocDropZone onPick={uploadFile} />
          <div className="dhint" id="pFileName">
            {file ? `${file.name} · ${(file.size / 1024).toFixed(0)} KB` : ""}
          </div>
          <DocStatus status={st} />
          <div id="xResult">
            {result && <PattaUploadResult p={result.p} r={result.r} hasEC={result.hasEC} onFetchEC={goEC} />}
          </div>
        </>
      )}
    </Modal>
  );
}
