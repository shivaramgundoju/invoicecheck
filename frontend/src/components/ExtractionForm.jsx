function Field({
  id,
  label,
  value,
  onChange,
  type = "text",
  inputMode,
  autoComplete = "off",
  className = "",
  inputClassName = "",
}) {
  return (
    <div className={className}>
      <label htmlFor={id} className="field-label">
        {label}
      </label>
      <input
        id={id}
        type={type}
        inputMode={inputMode}
        autoComplete={autoComplete}
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value)}
        className={`field-input ${inputClassName}`}
      />
    </div>
  );
}

function SectionHeading({ title, description }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      {description && <p className="mt-1 text-xs text-neutral-500">{description}</p>}
    </div>
  );
}

export default function ExtractionForm({
  form,
  onChange,
  onLineItemChange,
  onAddLineItem,
  onRemoveLineItem,
  onSave,
  saving,
  dirty,
  error,
  notice,
  reviewed,
}) {
  function handleSubmit(event) {
    event.preventDefault();
    onSave();
  }

  return (
    <section className="surface" aria-labelledby="extraction-heading">
      <div className="border-b border-line px-5 py-4 sm:px-6">
        <h2 id="extraction-heading" className="text-base font-semibold tracking-[-0.01em]">
          Extracted information
        </h2>
        <p className="mt-1 text-sm text-neutral-500">
          Edit any value that does not match the original document.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="px-5 py-5 sm:px-6 sm:py-6">
        <SectionHeading
          title="Supplier information"
          description="Names and references printed on the invoice."
        />

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field
            id="vendor-name"
            label="Vendor name"
            value={form.vendor_name}
            onChange={(value) => onChange("vendor_name", value)}
            className="sm:col-span-2"
          />

          <div className="sm:col-span-2">
            <label htmlFor="vendor-address" className="field-label">
              Vendor address
            </label>
            <textarea
              id="vendor-address"
              rows={2}
              value={form.vendor_address}
              onChange={(event) => onChange("vendor_address", event.target.value)}
              className="field-input resize-y"
            />
          </div>

          <Field
            id="invoice-number"
            label="Invoice number"
            value={form.invoice_number}
            onChange={(value) => onChange("invoice_number", value)}
          />
          <Field
            id="purchase-order"
            label="Purchase order number"
            value={form.purchase_order_number}
            onChange={(value) => onChange("purchase_order_number", value)}
          />
          <Field
            id="invoice-date"
            label="Invoice date"
            type="date"
            value={form.invoice_date}
            onChange={(value) => onChange("invoice_date", value)}
          />
          <Field
            id="due-date"
            label="Due date"
            type="date"
            value={form.due_date}
            onChange={(value) => onChange("due_date", value)}
          />
        </div>

        <div className="mt-7 border-t border-line pt-6">
          <SectionHeading
            title="Financial information"
            description="Amounts are verified using the values printed on the invoice."
          />
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Field
              id="subtotal"
              label="Subtotal"
              inputMode="decimal"
              value={form.subtotal}
              onChange={(value) => onChange("subtotal", value)}
            />
            <Field
              id="tax-amount"
              label="Tax amount"
              inputMode="decimal"
              value={form.tax_amount}
              onChange={(value) => onChange("tax_amount", value)}
            />
            <Field
              id="additional-charges"
              label="Additional charges"
              inputMode="decimal"
              value={form.additional_charges}
              onChange={(value) => onChange("additional_charges", value)}
            />
            <Field
              id="discount"
              label="Discount"
              inputMode="decimal"
              value={form.discount}
              onChange={(value) => onChange("discount", value)}
            />
            <Field
              id="total-amount"
              label="Total amount"
              inputMode="decimal"
              value={form.total_amount}
              onChange={(value) => onChange("total_amount", value)}
              inputClassName="font-semibold"
            />
            <Field
              id="currency"
              label="Currency"
              value={form.currency}
              onChange={(value) => onChange("currency", value)}
            />
          </div>
        </div>

        <div className="mt-7 border-t border-line pt-6">
          <div className="flex items-start justify-between gap-4">
            <SectionHeading
              title="Line items"
              description={
                form.currency
                  ? `Amounts shown in ${form.currency}.`
                  : "Currency has not been recorded."
              }
            />
            <button
              type="button"
              onClick={onAddLineItem}
              className="shrink-0 text-xs font-medium text-neutral-700 underline decoration-neutral-300 underline-offset-4 hover:text-ink"
            >
              + Add line item
            </button>
          </div>

          {form.line_items.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-neutral-300 bg-[#fbfbfa] px-4 py-5 text-sm text-neutral-500">
              No line items were extracted. Add one if the invoice itemises charges.
            </div>
          ) : (
            <>
              <p className="mt-3 text-[11px] text-neutral-500 sm:hidden">
                Scroll the table sideways to edit every line item field.
              </p>
              <div className="relative mt-4 overflow-x-auto rounded-lg border border-line">
                <table className="w-full min-w-[600px] border-collapse text-left">
                  <thead className="bg-[#fafaf8]">
                    <tr className="text-[11px] uppercase tracking-[0.06em] text-neutral-500">
                      <th scope="col" className="px-2.5 py-2.5 font-medium">
                        Description
                      </th>
                      <th scope="col" className="w-[58px] px-2 py-2.5 font-medium">
                        Qty
                      </th>
                      <th scope="col" className="w-[96px] px-2 py-2.5 font-medium">
                        Unit price
                      </th>
                      <th scope="col" className="w-[76px] px-2 py-2.5 font-medium">
                        Tax
                      </th>
                      <th scope="col" className="w-[96px] px-2 py-2.5 font-medium">
                        Line total
                      </th>
                      <th scope="col" className="w-[58px] px-1.5 py-2.5">
                        <span className="sr-only">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {form.line_items.map((item, index) => (
                      <tr key={item._key}>
                        <td className="px-1.5 py-2.5 align-top">
                          <label htmlFor={`item-${item._key}-description`} className="sr-only">
                            Description for line item {index + 1}
                          </label>
                          <input
                            id={`item-${item._key}-description`}
                            value={item.description}
                            onChange={(event) =>
                              onLineItemChange(index, "description", event.target.value)
                            }
                            className="w-full rounded-md border border-transparent bg-transparent px-1.5 py-1.5 text-sm text-ink outline-none focus:border-line focus:bg-white focus:ring-2 focus:ring-neutral-900/5"
                            placeholder="Item description"
                          />
                        </td>
                        {["quantity", "unit_price", "tax", "line_total"].map((field) => (
                          <td key={field} className="px-1.5 py-2.5 align-top">
                            <label
                              htmlFor={`item-${item._key}-${field}`}
                              className="sr-only"
                            >
                              {field.replace("_", " ")} for line item {index + 1}
                            </label>
                            <input
                              id={`item-${item._key}-${field}`}
                              value={item[field] ?? ""}
                              onChange={(event) =>
                                onLineItemChange(index, field, event.target.value)
                              }
                              inputMode="decimal"
                              className="w-full rounded-md border border-transparent bg-transparent px-1.5 py-1.5 text-sm text-ink outline-none focus:border-line focus:bg-white focus:ring-2 focus:ring-neutral-900/5"
                            />
                          </td>
                        ))}
                        <td className="px-1.5 py-2.5 text-right align-top">
                          <button
                            type="button"
                            onClick={() => onRemoveLineItem(index)}
                            className="mt-1 text-xs font-medium text-neutral-500 hover:text-red-700"
                            aria-label={`Remove line item ${index + 1}`}
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>

        <div className="mt-7 border-t border-line pt-5">
          {error && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
            >
              {error}
            </div>
          )}

          {notice && (
            <p className="mb-4 flex items-center gap-2 text-sm text-neutral-600">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
              {notice}
            </p>
          )}

          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs leading-5 text-neutral-500">
              {reviewed && dirty && "Saving a correction will reopen this invoice for review."}
              {reviewed && !dirty && "This invoice has been marked as reviewed."}
              {!reviewed && dirty && "You have unsaved changes."}
              {!reviewed && !dirty && "Values are saved as shown."}
            </p>
            <button type="submit" className="btn-primary" disabled={!dirty || saving}>
              {saving && <span className="spinner" aria-hidden="true" />}
              {saving ? "Saving changes" : "Save changes"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
