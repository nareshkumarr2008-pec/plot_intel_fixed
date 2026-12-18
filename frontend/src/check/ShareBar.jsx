// Download PDF (the browser's "Save as PDF" of this page), Share on WhatsApp (the PDF, then a WhatsApp message to
// attach it to: no link is shared), a lawyer to review it, and checked plots for sale on the website.
import { WEBSITE_URL } from "../lib/site.js";

/** the WhatsApp message that goes with the PDF */
export const shareText = (title, line) => `${title}: ${line} Land check from PlotChoice. The report is attached as a PDF.`;

export function printPdf(title) {
  const old = document.title;
  document.title = title;
  try {
    window.print();
  } finally {
    document.title = old;
  }
}

export default function ShareBar({ title, line, sample = false }) {
  const share = () => {
    printPdf(title);
    window.open(`https://wa.me/?text=${encodeURIComponent(shareText(title, line))}`, "_blank", "noopener");
  };
  return (
    <section className="rs-section share-bar" aria-label="Save and share">
      <div className="rs-actions">
        <button type="button" className="rs-btn rs-btn-blue" onClick={() => printPdf(title)}>
          Download PDF
        </button>
        <button type="button" className="rs-btn" onClick={share} disabled={sample}>
          Share on WhatsApp
        </button>
        {WEBSITE_URL && (
          <a className="rs-btn" href={`${WEBSITE_URL}/contact`}>
            Get a lawyer to review
          </a>
        )}
      </div>
      {WEBSITE_URL && (
        <p className="share-more">
          <a href={`${WEBSITE_URL}/buy?s=LAND`}>Checked plots for sale on PlotChoice</a>
        </p>
      )}
    </section>
  );
}
