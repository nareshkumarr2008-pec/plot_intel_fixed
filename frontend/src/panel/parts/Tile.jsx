import Ico from "./Ico.jsx";

/** a tile: `cls` is what follows "act" (e.g. "ready on bad") */
export default function Tile({ id, cls = "", icon, title, onClick, pointer, children }) {
  return (
    <div
      className={`act${cls ? " " + cls : ""}`}
      id={id}
      title={title}
      onClick={onClick}
      style={pointer ? { cursor: "pointer" } : undefined}
    >
      <div className="ic">
        <Ico>{icon}</Ico>
      </div>
      {children}
    </div>
  );
}
