import { useState } from "react";
import { initialTheme } from "./initialTheme.js";

/** Report theme state: [theme, toggleTheme]; the choice is remembered in localStorage. */
export function useTheme() {
  const [theme, setTheme] = useState(initialTheme);
  const toggleTheme = () => {
    const nt = theme === "dark" ? "light" : "dark";
    setTheme(nt);
    try {
      localStorage.setItem("ff-atlas-theme", nt);
    } catch {
      /* storage off */
    }
  };
  return [theme, toggleTheme];
}
