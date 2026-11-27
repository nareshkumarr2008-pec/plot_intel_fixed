/** Initial theme. The report is light-only for now (the dark CSS is commented out in styles/report/01-base.css). */
export function initialTheme() {
  return "light";
  /* Dark theme switched off. To bring it back, restore this (saved choice, else the OS preference):
  try {
    const t = localStorage.getItem("ff-atlas-theme");
    if (t === "light" || t === "dark") return t;
  } catch {
    // storage off
  }
  return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  */
}
