import {
  formatDate,
  formatMoney,
  overallStatusInfo,
} from "../utils/display.js";

const shortStatus = {
  ready_for_clerk_review: "Ready",
  needs_human_review: "Review",
  potential_duplicate: "Duplicate",
};

export default function RecentInvoices({
  invoices,
  activeInvoiceId,
  onSelect,
  loadingInvoiceId,
}) {
  if (invoices.length === 0) return null;

  return (
    <section className="surface mt-8" aria-labelledby="recent-heading">
      <div className="flex flex-col gap-1 border-b border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <h2 id="recent-heading" className="text-base font-semibold tracking-[-0.01em]">
          Recent invoices
        </h2>
        <p className="text-xs text-neutral-500">Select an invoice to reopen it.</p>
      </div>

      <div className="relative overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">Previously uploaded invoices</caption>
          <thead>
            <tr className="border-b border-line bg-[#fafaf8] text-[11px] uppercase tracking-[0.06em] text-neutral-500">
              <th scope="col" className="px-4 py-3 font-medium sm:px-6">
                Invoice
              </th>
              <th scope="col" className="px-2 py-3 font-medium sm:px-3">
                Vendor
              </th>
              <th scope="col" className="hidden px-3 py-3 font-medium sm:table-cell">
                Total
              </th>
              <th scope="col" className="hidden px-3 py-3 font-medium lg:table-cell">
                Date
              </th>
              <th scope="col" className="hidden px-3 py-3 font-medium sm:table-cell">
                Status
              </th>
              <th scope="col" className="hidden px-3 py-3 font-medium xl:table-cell">
                Review
              </th>
              <th scope="col" className="px-4 py-3 sm:px-6">
                <span className="sr-only">Open invoice</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {invoices.map((invoice) => {
              const status = overallStatusInfo(invoice.overall_status);
              const active = invoice.id === activeInvoiceId;
              return (
                <tr
                  key={invoice.id}
                  className={active ? "bg-[#f7f7f4]" : "hover:bg-[#fbfbf9]"}
                >
                  <td className="whitespace-nowrap px-4 py-3.5 text-sm font-medium text-neutral-800 sm:px-6">
                    {invoice.invoice_number || `Invoice #${invoice.id}`}
                  </td>
                  <td className="max-w-[160px] px-2 py-3.5 sm:max-w-[240px] sm:px-3">
                    <p className="truncate text-sm text-neutral-700">
                      {invoice.vendor_name || "Not extracted"}
                    </p>
                    <p className="mt-0.5 flex flex-wrap items-center gap-x-1.5 text-[11px] text-neutral-500 sm:hidden">
                      <span className="flex items-center gap-1.5">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${status.dotClass}`}
                          aria-hidden="true"
                        />
                        {shortStatus[invoice.overall_status] || status.label}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>{formatMoney(invoice.total_amount, invoice.currency)}</span>
                    </p>
                  </td>
                  <td className="hidden px-3 py-3.5 text-sm text-neutral-700 sm:table-cell">
                    {formatMoney(invoice.total_amount, invoice.currency)}
                  </td>
                  <td className="hidden px-3 py-3.5 text-sm text-neutral-600 lg:table-cell">
                    {formatDate(invoice.invoice_date)}
                  </td>
                  <td className="hidden px-3 py-3.5 sm:table-cell">
                    <span className="flex items-center gap-2 whitespace-nowrap text-xs text-neutral-600">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${status.dotClass}`}
                        aria-hidden="true"
                      />
                      {shortStatus[invoice.overall_status] || status.label}
                    </span>
                  </td>
                  <td className="hidden px-3 py-3.5 text-xs text-neutral-600 xl:table-cell">
                    {invoice.review_status === "reviewed" ? "Reviewed" : "Pending"}
                  </td>
                  <td className="px-4 py-3.5 text-right sm:px-6">
                    <button
                      type="button"
                      onClick={() => onSelect(invoice.id)}
                      disabled={loadingInvoiceId === invoice.id}
                      className="text-xs font-medium text-neutral-700 underline decoration-neutral-300 underline-offset-4 hover:text-ink disabled:cursor-wait disabled:text-neutral-400"
                    >
                      {loadingInvoiceId === invoice.id ? "Opening…" : "Open"}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
