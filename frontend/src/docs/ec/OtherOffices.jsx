// #eOffices: the other registration offices that list this village, each with a button to search its EC too.
import CaptchaBox from "./CaptchaBox.jsx";

const STATUS = { searched: "EC read together with this one", nil: "Nil EC: nothing registered there" };

export default function OtherOffices({ o, village }) {
  if (!o.offices.length) return null;
  const busy = o.offices.some((x) => x.status === "busy" || x.status === "captcha");
  return (
    <div id="eOffices" className="dhint">
      <b>
        {village || "This village"} is also on the list of {o.offices.map((x) => x.sro).join(" and ")}.
      </b>{" "}
      When an office is split or a village moves to another office, the deeds registered before the change stay in the
      old office&apos;s EC. Search the same survey there too, so the title chain and the loans cover both.
      <ul>
        {o.offices.map((x, i) => (
          <li key={x.sro_code}>
            {x.sro} ({x.district}
            {x.closed ? ", a closed office" : ""}){" · "}
            {STATUS[x.status] ? (
              <span className="eoDone">{STATUS[x.status]}</span>
            ) : (
              <button type="button" className="dbtn link" disabled={busy} onClick={() => o.start(i)}>
                Search {x.sro} too
              </button>
            )}
            {x.message ? <div className="eoMsg">{x.message}</div> : null}
          </li>
        ))}
      </ul>
      <CaptchaBox cap={o.cap} setCap={o.setCap} inputRef={o.capRef} onSubmit={o.submit} idPrefix="eo" />
      {o.joined ? <div id="eoJoined">Across the ECs: {o.joined.verdict}</div> : null}
    </div>
  );
}
