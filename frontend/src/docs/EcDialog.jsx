// Encumbrance Certificate dialog.
//
// Props (all optional):
//   forReport  opened by the land-report run: once the EC and the loan check are done it opens the next step or
//              the report.
//   parcel     an EC for a plot that is NOT on the map (made from an uploaded Patta). Then the facts do not go
//              to the store: they live in the dialog, start from `facts` and every change is handed to
//              `onFacts(newFactsObject)`; the finished report opens with {force, parcel, facts}.
//   facts      initial facts object for that off-map plot ({} if omitted).
//   onFacts    optional callback (facts) => void, called with the full facts object after each change.
//   joint      ids of other surveys of the report's group in the same village: they are searched in the same EC
//              (one captcha) and each gets the EC and its loan check.
// The parts are in ./ec/ (EcBody is the layout, useEcFlow the state machine).
import { useContext, useEffect, useMemo } from "react";
import { useStore } from "../store/useStore.js";
import { InlineModalContext } from "./Modal.jsx";
import EcBody from "./ec/EcBody.jsx";

export default function EcDialog(props) {
  const inline = useContext(InlineModalContext);
  const current = useStore((s) => s.parcel);
  const group = useStore((s) => s.group);
  const p = props.parcel || current;
  const others = useMemo(
    () => (props.parcel ? [] : (props.joint || []).map((id) => group.find((q) => q.id === id)).filter(Boolean)),
    [props.parcel, props.joint, group],
  );
  useEffect(() => {
    if (!p && !inline) useStore.getState().closeDialog();
  }, [p, inline]);
  if (!p && !inline) return null;
  return <EcBody {...props} p={p || {}} others={others} />;
}
