// Offices a buyer is sent to, named from the plot's own records where we have them.
export const sroOffice = (p, f) => {
  const sro = f.ec?.sro || p.sro;
  return sro ? `the ${sro} Sub-Registrar office` : "the Sub-Registrar office for this village";
};
export const tahsildarOffice = (p) => (p.taluk ? `the ${p.taluk} Tahsildar office` : "the taluk Tahsildar office");
export const vaoOffice = (p) =>
  p.village ? `the Village Administrative Officer (VAO) of ${p.village}` : "the Village Administrative Officer (VAO)";
