// The map checks shown in the plot panel (road widening, water, groundwater, power, burial, nearby, TASMAC).
// One file per check in ./checks/. Each `xxxCheck(data, ...)` returns
//   null                         -> nothing to show (the check is absent from the plot)
//   { act, cls, body }           -> act: tile state appended to "act" ("on bad", "on warn", "on good", "on", "");
//                                   cls: extra class on the details box ("rw small near" ...); body: JSX
// PlotPanel renders the box and the matching tile; clicking the tile scrolls to the box.
export { rwCheck } from "./checks/rwCheck.jsx";
export { waterCheck } from "./checks/waterCheck.jsx";
export { gwCheck } from "./checks/gwCheck.jsx";
export { powerCheck } from "./checks/powerCheck.jsx";
export { burialCheck } from "./checks/burialCheck.jsx";
export { nearbyCheck } from "./checks/nearbyCheck.jsx";
export { tasmacCheck } from "./checks/tasmacCheck.jsx";
