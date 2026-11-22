import { Fragment } from "react";

// legacy `a.join("<br>")`
export const br = (items) =>
  items.map((it, i) => (
    <Fragment key={i}>
      {i > 0 && <br />}
      {it}
    </Fragment>
  ));
