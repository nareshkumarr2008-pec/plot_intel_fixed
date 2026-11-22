// "run fully" banner: shown when the land-report chain opened the EC dialog.
import { stepLabel } from "../chain.js";

export default function EcRunBanner({ chain, parcelProp, onSkip }) {
  return (
    <div className="rprun">
      <b>{chain && !parcelProp ? stepLabel(chain) + " · EC" : "Land report"}</b> Type the captcha when it appears.
      The EC and loan check run, then the report opens by itself.{" "}
      <a href="#" id="eSkip" onClick={onSkip}>
        Skip the EC and open the report now
      </a>
    </div>
  );
}
