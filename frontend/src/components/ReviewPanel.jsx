import {
  formatDateTime,
  overallStatusInfo,
} from "../utils/display.js";

export default function ReviewPanel({
  invoice,
  onMarkReviewed,
  reviewing,
  error,
  hasUnsavedChanges,
}) {
  const overall = overallStatusInfo(invoice.overall_status);
  const isReviewed = invoice.review_status === "reviewed";

  return (
    <section className="surface" aria-labelledby="review-heading">
      <div className="border-b border-line px-5 py-4">
        <h2 id="review-heading" className="text-base font-semibold tracking-[-0.01em]">
          Human review
        </h2>
        <p className="mt-1 text-sm text-neutral-500">
          A person must check the source document before sign-off.
        </p>
      </div>

      <div className="px-5 py-5">
        <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-neutral-500">
          Overall status
        </p>
        <div className="mt-2 flex items-start gap-2.5">
          <span
            className={`mt-2 h-2 w-2 shrink-0 rounded-full ${overall.dotClass}`}
            aria-hidden="true"
          />
          <p className="text-lg font-semibold tracking-[-0.015em] text-ink">
            {overall.label}
          </p>
        </div>
        <p className="mt-3 text-sm leading-6 text-neutral-600">{overall.detail}</p>

        <div className="mt-5 border-t border-line pt-4">
          <p className="text-xs text-neutral-500">
            Review status:{" "}
            <span className="font-medium text-neutral-700">
              {isReviewed ? "Reviewed" : "Pending review"}
            </span>
          </p>
          {isReviewed && invoice.reviewed_at && (
            <p className="mt-1 text-xs text-neutral-500">
              Marked reviewed {formatDateTime(invoice.reviewed_at)}
            </p>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}

        <button
          type="button"
          onClick={onMarkReviewed}
          disabled={reviewing || isReviewed || hasUnsavedChanges}
          className="btn-primary mt-5 w-full"
        >
          {reviewing && <span className="spinner" aria-hidden="true" />}
          {reviewing
            ? "Updating review"
            : isReviewed
              ? "Marked as reviewed"
              : "Mark as Reviewed"}
        </button>

        {hasUnsavedChanges && !isReviewed && (
          <p className="mt-2 text-xs leading-5 text-neutral-500">
            Save your changes before marking the invoice as reviewed.
          </p>
        )}
        {isReviewed && hasUnsavedChanges && (
          <p className="mt-2 text-xs leading-5 text-neutral-500">
            Save your correction to reopen this invoice for review.
          </p>
        )}

        <p className="mt-4 text-[11px] leading-5 text-neutral-500">
          Marking as reviewed records a human check only. It does not approve, schedule or
          make a payment.
        </p>
      </div>
    </section>
  );
}
