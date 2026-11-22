// Remember the mobile number for the next OTP request (silently skipped when storage is off).
export const saveMobile = (m) => {
  try {
    localStorage.setItem("lv_mobile", m);
  } catch {
    /* storage off */
  }
};
