// "Survey 374 has sub-divisions on eservices: 1, 2, 3." -> one button per sub-division.
export default function SubdivPicker({ survey, list, onPick }) {
  return (
    <>
      <span className="derr">
        Survey {survey} has {list.length} sub-divisions on eservices. Which one is this plot?
      </span>
      <div className="drow" style={{ flexWrap: "wrap", gap: "6px", marginTop: "6px" }}>
        {list.map((v) => (
          <button type="button" key={v} className="dbtn link xsubpick" data-v={v} onClick={() => onPick(v)}>
            {v}
          </button>
        ))}
      </div>
    </>
  );
}
