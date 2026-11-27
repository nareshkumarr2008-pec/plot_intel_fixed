// Report fonts as CSS text (@font-face rules), self-hosted from @fontsource: Vite copies the .woff2 files into
// /assets/ and rewrites the url()s, so no request goes to a third-party font CDN.
// Inter covers Latin; Noto Sans Tamil fills in Tamil glyphs (owner names, village names) via the font stack.
// The iframe report, the "open in new window" snapshot and Save-as-PDF all get these through reportCssText.js
// (the frame document has <base href=origin>, so the /assets/ urls resolve there too).
import inter from "@fontsource-variable/inter/wght.css?inline";
import tamil from "@fontsource-variable/noto-sans-tamil/wght.css?inline";

export default [inter, tamil].join("\n");
