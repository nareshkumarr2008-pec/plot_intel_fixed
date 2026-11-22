/** Initial theme: saved choice, else the OS preference (legacy initialTheme). */
export function initialTheme() {
  try {
    const t = localStorage.getItem("ff-atlas-theme");
    if (t === "light" || t === "dark") return t;
  } catch {
    /* storage off */
  }
  return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
