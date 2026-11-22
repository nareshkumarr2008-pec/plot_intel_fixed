// One bar per score category.
export function ScoreBars({ cats }) {
  return (
    <div className="bars">
      {cats.map((c, i) => (
        <div className="bar" key={i}>
          <div className="bt">
            <span>{c.name}</span>
            <i>
              {c.note}
              {c.src ? ` · ${c.done ? "from" : "needs"}: ${c.src}` : ""}
            </i>
            <b>
              {c.pts}
              <small>/{c.max}</small>
            </b>
          </div>
          <div className="bk">
            <div
              style={{ width: `${((c.pts / c.max) * 100).toFixed(0)}%` }}
              className={c.pts === 0 ? "z" : c.pts / c.max > 0.6 ? "h" : ""}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
