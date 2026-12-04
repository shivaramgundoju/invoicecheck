import { validationStatusInfo } from "../utils/display.js";

export default function VerificationResults({ invoice }) {
  const checks = invoice.validation_results || [];
  const warnings = invoice.extraction_warnings || [];
  const attentionCount = checks.filter(
    (check) => check.status === "warning" || check.status === "failed",
  ).length;

  return (
    <section className="surface" aria-labelledby="verification-heading">
      <div className="flex flex-col gap-2 border-b border-line px-5 py-4 sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <div>
          <h2 id="verification-heading" className="text-base font-semibold tracking-[-0.01em]">
            Verification Results
          </h2>
          <p className="mt-1 text-sm text-neutral-500">
            Automated checks run by the application. These are not payment approvals.
          </p>
        </div>
        <p className="shrink-0 pt-0.5 text-xs text-neutral-500">
          {attentionCount === 0
            ? "No issues detected"
            : `${attentionCount} check${attentionCount === 1 ? "" : "s"} need attention`}
        </p>
      </div>

      <div className="px-5 py-1 sm:px-6">
        <ul className="divide-y divide-line">
          {checks.map((check) => {
            const status = validationStatusInfo(check.status);
            return (
              <li key={check.code} className="flex gap-3 py-4">
                <span
                  className={`mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full ${status.dotClass}`}
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                    <p className="text-sm font-medium text-neutral-800">{check.label}</p>
                    <p className={`text-[11px] font-medium ${status.textClass}`}>
                      {status.label}
                    </p>
                  </div>
                  <p className="mt-1 text-sm leading-6 text-neutral-600">{check.message}</p>
                </div>
              </li>
            );
          })}
        </ul>
      </div>

      {warnings.length > 1 && (
        <div className="mx-5 mb-4 rounded-lg border border-line bg-[#fbfbf9] px-4 py-3 sm:mx-6">
          <p className="text-xs font-medium text-neutral-700">Extraction notes</p>
          <ul className="mt-2 space-y-1.5">
            {warnings.map((warning) => (
              <li key={warning} className="text-xs leading-5 text-neutral-600">
                {warning}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="border-t border-line px-5 py-3.5 sm:px-6">
        <p className="text-[11px] leading-5 text-neutral-500">
          Duplicate checks only search invoices stored in this application. They cannot
          confirm whether an invoice was already paid through the council’s payment system.
        </p>
      </div>
    </section>
  );
}
