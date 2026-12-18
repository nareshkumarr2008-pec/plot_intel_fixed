/** "MEDIUM" -> "Medium": the level reads as a word, not a shout */
export const levelWord = (level) => level.charAt(0) + level.slice(1).toLowerCase();

export function ScoreBlock({ n, level }) {
  return (
    <div className={`score ${level.toLowerCase()}`}>
      <div className="eyebrow">Risk score</div>
      <div className="sn">
        {n}
        <small>/100</small>
      </div>
      <div className="sl">{levelWord(level)} risk</div>
      <div className="sbar">
        <span style={{ width: `${Math.min(100, n)}%` }}></span>
      </div>
    </div>
  );
}
