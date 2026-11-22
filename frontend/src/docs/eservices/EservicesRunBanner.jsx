// "run fully" banner: shown when the land-report chain opened the dialog.
import { advance, stepLabel } from "../chain.js";

export default function EservicesRunBanner({ chain, isAreg }) {
  return (
    <div className="rprun">
      <b>
        {stepLabel(chain)} · {isAreg ? "A-Register (temple / water body / poramboke)" : "Patta / Chitta"}
      </b>{" "}
      The form fills by itself and the OTP goes to your saved mobile number. Type the OTP; the next step starts by
      itself.{" "}
      <a
        href="#"
        id="xSkip"
        onClick={(ev) => {
          ev.preventDefault();
          advance();
        }}
      >
        Skip this step
      </a>
    </div>
  );
}
