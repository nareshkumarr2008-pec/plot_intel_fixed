// "District > Taluk taluk > Village" line (what the fetcher will pick on eservices).
export default function EservicesLocation({ p }) {
  const rc = p.rev_codes || {};
  return (
    <div className="xloc">
      <b>{p.district || ""}</b> › <b>{p.taluk || ""}</b> taluk › <b>{p.village || ""}</b>
      <span className="dhint">
        {rc.district ? `codes ${rc.district} / ${rc.taluk} / ${rc.village} · ` : ""}the fetcher picks these in
        eservices' own dropdowns
      </span>
    </div>
  );
}
