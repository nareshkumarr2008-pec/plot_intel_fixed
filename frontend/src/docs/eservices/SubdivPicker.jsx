// Crisp sub-division selector shown when a survey has multiple sub-divisions on eservices.
export default function SubdivPicker({ survey, list, onPick }) {
  return (
    <div className="subpick-box">
      <div className="subpick-hd">
        <b>Sub-division required</b> — Survey {survey} has {list.length} sub-divisions on eservices.tn.gov.in. Pick one to continue:
      </div>
      <div className="subpick-list">
        {list.map((v) => (
          <button type="button" key={v} className="subpick-btn xsubpick" data-v={v} onClick={() => onPick(v)}>
            {v}
          </button>
        ))}
      </div>
    </div>
  );
}
