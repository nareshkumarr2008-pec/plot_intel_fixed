// Patta only: search by survey number or by patta number.
export default function SearchByRadios({ by, setV, resetPortalSession }) {
  return (
    <div className="drow">
      <b>Search by</b>
      <label className="inl">
        <input
          type="radio"
          name="xBy"
          value="survey"
          checked={by === "survey"}
          onChange={() => {
            setV("by", "survey");
            resetPortalSession?.();
          }}
        />{" "}
        Survey number
      </label>
      <label className="inl">
        <input
          type="radio"
          name="xBy"
          value="patta"
          checked={by === "patta"}
          onChange={() => {
            setV("by", "patta");
            resetPortalSession?.();
          }}
        />{" "}
        Patta number
      </label>
    </div>
  );
}
