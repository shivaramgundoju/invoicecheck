import { documentUrl } from "../services/api.js";
import { textSourceLabel } from "../utils/display.js";

export default function DocumentPreview({ invoice }) {
  const sourceUrl = documentUrl(invoice.document_url);
  const isPdf = invoice.file_type === "application/pdf";

  return (
    <section className="surface overflow-hidden" aria-labelledby="document-heading">
      <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <h2 id="document-heading" className="text-sm font-semibold text-ink">
            Original document
          </h2>
          <p className="mt-1 truncate text-xs text-neutral-500" title={invoice.file_name}>
            {invoice.file_name}
          </p>
        </div>
        <a
          href={sourceUrl}
          target="_blank"
          rel="noreferrer"
          className="shrink-0 text-xs font-medium text-neutral-600 underline decoration-neutral-300 underline-offset-4 hover:text-ink"
        >
          Open in new tab
        </a>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line bg-[#fbfbf9] px-5 py-2.5 text-[11px] text-neutral-500">
        <span>{textSourceLabel(invoice.text_source)}</span>
        {invoice.ocr_confidence !== null && invoice.ocr_confidence !== undefined && (
          <span>OCR confidence {invoice.ocr_confidence.toFixed(0)}%</span>
        )}
        <span>{invoice.extraction_label}</span>
      </div>

      <div className="bg-[#f0f0ec] p-2 sm:p-3">
        {isPdf ? (
          <iframe
            src={sourceUrl}
            title={`Preview of ${invoice.file_name}`}
            className="h-[540px] w-full rounded-md border border-neutral-200 bg-white lg:h-[620px]"
          />
        ) : (
          <div className="flex min-h-[320px] items-center justify-center overflow-auto rounded-md border border-neutral-200 bg-white p-3">
            <img
              src={sourceUrl}
              alt={`Original invoice document: ${invoice.file_name}`}
              className="max-h-[600px] max-w-full object-contain"
            />
          </div>
        )}
      </div>

      <p className="px-5 py-3 text-[11px] leading-4 text-neutral-500">
        Compare this document with the extracted values. If the preview does not load, use
        “Open in new tab”.
      </p>
    </section>
  );
}
