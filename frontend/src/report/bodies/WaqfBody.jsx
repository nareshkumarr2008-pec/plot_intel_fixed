import { dmy } from "../logic.js";
import { Kv } from "./ui/Kv.jsx";
import { NotChecked } from "./ui/NotChecked.jsx";
import { Src } from "./ui/Src.jsx";
import { s } from "./ui/s.js";

export function WaqfBody({ f }) {
  const Q = f.waqf;
  if (!Q) return <NotChecked what="the Waqf Board lands list – use the “Waqf land” button (one captcha)" />;
  const list = (Q.matches || []).length ? Q.matches : Q.check || [];
  return (
    <>
      {Q.status === "waqf" ? (
        <div className="alert bad">
          <b>This survey is listed as Waqf land.</b> Waqf property cannot be sold.
        </div>
      ) : null}
      <Kv
        rows={[
          [
            "Result",
            {
              waqf: "Listed as Waqf land",
              check: "Possible entry – check",
              clear: "Not in the Waqf Lands List",
            }[Q.status] || "–",
          ],
          [
            "Searched",
            `${s(Q.searched?.village || "")} · survey ${s(Q.searched?.survey_no || "")}${Q.searched?.sub_division ? "/" + s(Q.searched.sub_division) : ""}`,
          ],
          [
            "Coverage",
            `${Q.institutions_checked} of ${Q.institutions_found} Waqf institution(s) in the ${s(Q.scope)}, ${Q.land_rows_read} land entries read${Q.capped ? " (list was long; not all checked)" : ""}`,
          ],
          ...list.map((m) => [
            s(m.waqf_name_en || m.waqf_name || "Waqf institution"),
            `ID ${s(m.waqf_id)} · ${s(m.village || m.town)} · survey ${s(m.survey)}${m.subdiv ? "/" + s(m.subdiv) : ""}${m.extent ? " · " + s(m.extent) : ""}${m.why ? " · " + s(m.why) : ""}`,
          ]),
        ]}
      />
      <Src>
        {`Source: ${s(Q.source)} · checked ${dmy(Q.when)}. Only lands the Waqf Board has published are covered.`}
      </Src>
    </>
  );
}
