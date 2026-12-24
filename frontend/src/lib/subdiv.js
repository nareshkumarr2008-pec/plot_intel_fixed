// The map often has no sub-division, or an older one; once the person picks or types one, or a step finds it,
// every record fetch reuses it.
import { useStore } from "../store/useStore.js";

import { sameSub } from "./subdivMatch.js";

export { sameSub };

/** sub-division to use for this plot: the one remembered from an earlier step, else the map's */
export const subFor = (p) => {
  const facts = p && useStore.getState().getFacts(p);
  if (facts?.subdiv_choice === "All") return "";
  return facts?.subdiv_used || p?.subdiv || "";
};

export const rememberSub = (p, v) => {
  v = String(v || "").trim();
  if (p && v && v !== "-") {
    const facts = useStore.getState().getFacts(p);
    const previous =
      facts.subdiv_choice === "All" ? "" : facts.subdiv_choice || facts.subdiv_used || p.subdiv || "";
    const patch = {
      subdiv_used: v,
      subdiv_choice: v,
      subdivision_message: "",
      subdiv_selection_version: (facts.subdiv_selection_version || 0) + 1,
    };
    if (previous && !sameSub(previous, v)) patch.subdiv_geom = undefined;
    useStore.getState().setFact(p, patch);
  }
};

/** go back to the map's sub-division */
export const forgetSub = (p) =>
  p &&
  useStore.getState().setFact(p, {
    subdiv_used: undefined,
    subdiv_choice: undefined,
    subdiv_geom: undefined,
    subdivision_message: "",
    subdiv_selection_version: (useStore.getState().getFacts(p).subdiv_selection_version || 0) + 1,
  });

/** explicitly request the parent survey rather than retaining a previously chosen sub-division */
export const chooseAllSubdivisions = (p) =>
  p &&
  useStore.getState().setFact(p, {
    subdiv_used: undefined,
    subdiv_choice: "All",
    subdiv_geom: undefined,
    subdivision_message: "",
    subdiv_selection_version: (useStore.getState().getFacts(p).subdiv_selection_version || 0) + 1,
  });
