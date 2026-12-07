// Mobile number is intentionally not persisted across dialog sessions; clear any legacy entry.
const KEY = "lv_mobile";

export const readMobile = () => {
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* storage is off */
  }
  return "";
};

export const saveMobile = () => {
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* storage is off */
  }
};
