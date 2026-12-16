// Offices a buyer is sent to, named from the plot's own records where we have them.
export const sroOffice = (p, f) => {
  const sro = f.ec?.sro || p.sro;
  return sro ? `the ${sro} Sub-Registrar office` : "the Sub-Registrar office for this village";
};
export const tahsildarOffice = (p) => (p.taluk ? `the ${p.taluk} Tahsildar office` : "the taluk Tahsildar office");
export const vaoOffice = (p) =>
  p.village ? `the Village Administrative Officer (VAO) of ${p.village}` : "the Village Administrative Officer (VAO)";

const BODY_KIND = {
  corporation: "Corporation",
  municipality: "Municipality",
  town_panchayat: "Town Panchayat",
  village_panchayat: "Village Panchayat",
};

/** "Avadi Corporation" from the plot's local body (TNGIS outlines), or "" when it is not known */
export const localBodyName = (p) => {
  const L = p.local_body;
  if (L?.status !== "ok" || !L.name) return "";
  const kind = BODY_KIND[L.kind] || "";
  return kind && !new RegExp(`${kind}$`, "i").test(L.name) ? `${L.name} ${kind}` : L.name;
};
