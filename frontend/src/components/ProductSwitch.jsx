// "Find a plot | Check a plot": the same switch as in the website's header. Find a plot is the website's plot search;
// Check a plot is Plot Intel itself. Hidden when the website's address is not set (local runs).
import { WEBSITE_URL } from "../lib/site.js";
import { openHomePage } from "../lib/route.js";

export default function ProductSwitch() {
  if (!WEBSITE_URL) return null;
  return (
    <nav className="product-switch" aria-label="PlotChoice">
      <a href={`${WEBSITE_URL}/buy?s=LAND`}>Find a plot</a>
      <a
        href="#"
        aria-current="page"
        onClick={(e) => {
          e.preventDefault();
          openHomePage();
        }}
      >
        Check a plot
      </a>
    </nav>
  );
}
