// "<what>: data not loaded - run <cmd> once, then restart the map server."
export default function NotLoaded({ what, cmd }) {
  return (
    <>
      <b className="t">{what}: data not loaded</b>
      <div className="m">
        Run <code>{cmd}</code> once, then restart the map server.
      </div>
    </>
  );
}
