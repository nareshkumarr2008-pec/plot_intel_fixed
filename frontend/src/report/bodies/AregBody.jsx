import { dmy, restrictedLabels } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";

export function AregBody({ f }) {
  if (!f.areg)
    return (
      <NotChecked what="land classification – fetch the A-Register (tile “Land type”) to see whether this is private, temple, water-body or poramboke land" />
    );
  const A = f.areg.land || {},
    r = restrictedLabels(A);
  return (
    <>
      {r.length ? (
        <div className="alert bad">
          <b>Classified as {r.join(", ")}.</b> This kind of land usually cannot be sold privately.
        </div>
      ) : null}
      <Src>
        {`Source: ${f.areg.source === "tslr" ? "TSLR extract (town land)" : "A-Register"}, Revenue Department (eservices.tn.gov.in) · read ${dmy(f.areg.when)}`}
      </Src>
      <Kv
        rows={[
          [
            "Reading",
            {
              restricted: "Restricted land",
              private: "Private (ryotwari)",
              check: "Check the land type",
              unknown: "Not clear from the extract",
            }[A.verdict] || "–",
          ],
          [
            "Land types found",
            (A.labels || []).length ? A.labels.join(", ") : "None of the watched types",
          ],
        ]}
      />
      <Src>
        Read by matching words in the extract (e.g. கோவில், ஏரி, புறம்போக்கு). The irrigation source column is ignored. Confirm on the
        extract itself.
      </Src>
    </>
  );
}
