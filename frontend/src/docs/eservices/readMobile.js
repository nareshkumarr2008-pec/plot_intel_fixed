// The mobile number remembered from the last OTP request ("" when storage is off).
export const readMobile = () => {
  try {
    return localStorage.getItem("lv_mobile") || "";
  } catch {
    return ""; // storage off
  }
};
