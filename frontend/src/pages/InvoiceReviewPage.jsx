import { useEffect, useRef, useState } from "react";
import DocumentPreview from "../components/DocumentPreview.jsx";
import ExtractionForm from "../components/ExtractionForm.jsx";
import RecentInvoices from "../components/RecentInvoices.jsx";
import ReviewPanel from "../components/ReviewPanel.jsx";
import UploadPanel from "../components/UploadPanel.jsx";
import VerificationResults from "../components/VerificationResults.jsx";
import {
  getHealth,
  getInvoice,
  listInvoices,
  markInvoiceReviewed,
  updateInvoice,
  uploadInvoice,
} from "../services/api.js";
import {
  ACCEPTED_EXTENSIONS,
  MAX_FILE_BYTES,
  fileExtension,
} from "../utils/display.js";

let lineItemCounter = 0;

function newLineItemKey() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  lineItemCounter += 1;
  return `line-${Date.now()}-${lineItemCounter}`;
}

function emptyLineItem() {
  return {
    _key: newLineItemKey(),
    description: "",
    quantity: "",
    unit_price: "",
    tax: "",
    line_total: "",
  };
}

function invoiceToForm(invoice) {
  return {
    vendor_name: invoice.vendor_name ?? "",
    vendor_address: invoice.vendor_address ?? "",
    invoice_number: invoice.invoice_number ?? "",
    invoice_date: invoice.invoice_date ?? "",
    due_date: invoice.due_date ?? "",
    purchase_order_number: invoice.purchase_order_number ?? "",
    currency: invoice.currency ?? "",
    subtotal: invoice.subtotal ?? "",
    tax_amount: invoice.tax_amount ?? "",
    additional_charges: invoice.additional_charges ?? "",
    discount: invoice.discount ?? "",
    total_amount: invoice.total_amount ?? "",
    line_items: invoice.line_items.map((item, index) => ({
      _key: `${invoice.id}-${item.id ?? index}`,
      description: item.description ?? "",
      quantity: item.quantity ?? "",
      unit_price: item.unit_price ?? "",
      tax: item.tax ?? "",
      line_total: item.line_total ?? "",
    })),
  };
}

function valueOrNull(value) {
  if (value === null || value === undefined) return null;
  const trimmed = String(value).trim();
  return trimmed === "" ? null : trimmed;
}

function updatePayload(form) {
  return {
    vendor_name: valueOrNull(form.vendor_name),
    vendor_address: valueOrNull(form.vendor_address),
    invoice_number: valueOrNull(form.invoice_number),
    invoice_date: form.invoice_date || null,
    due_date: form.due_date || null,
    purchase_order_number: valueOrNull(form.purchase_order_number),
    currency: valueOrNull(form.currency),
    subtotal: valueOrNull(form.subtotal),
    tax_amount: valueOrNull(form.tax_amount),
    additional_charges: valueOrNull(form.additional_charges),
    discount: valueOrNull(form.discount),
    total_amount: valueOrNull(form.total_amount),
    line_items: form.line_items.map((item) => ({
      description: item.description,
      quantity: valueOrNull(item.quantity),
      unit_price: valueOrNull(item.unit_price),
      tax: valueOrNull(item.tax),
      line_total: valueOrNull(item.line_total),
    })),
  };
}

function validateFile(file) {
  const extension = fileExtension(file.name);
  if (!ACCEPTED_EXTENSIONS.includes(extension)) {
    return "That file type is not supported. Choose a PDF, JPG or PNG file.";
  }
  if (file.size === 0) {
    return "This file is empty. Choose a different invoice.";
  }
  if (file.size > MAX_FILE_BYTES) {
    return "This file is larger than 10 MB. Reduce the file size and try again.";
  }
  return null;
}

function extractionNotice(invoice) {
  if (invoice.extraction_mode === "demo_parser") {
    return "No LLM API key is configured. These values came from a local rule parser, not AI, and may be incomplete.";
  }
  if (invoice.extraction_mode === "local_fallback") {
    return "AI extraction was unavailable. These values came from a local rule-based fallback and may be incomplete.";
  }
  if (invoice.extraction_mode === "manual") {
    return "No machine-readable text was found. Enter the invoice details manually from the original document.";
  }
  return null;
}

function ProcessingPanel({ startedAt }) {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const started = startedAt || Date.now();
    setElapsed(0);
    const timer = setInterval(() => {
      setElapsed(Math.floor((Date.now() - started) / 1000));
    }, 1000);
    return () => clearInterval(timer);
  }, [startedAt]);

  return (
    <section
      className="surface px-5 py-6 sm:px-6"
      aria-live="polite"
      aria-busy="true"
    >
      <div className="flex items-start gap-3">
        <span className="spinner mt-0.5" aria-hidden="true" />
        <div>
          <h2 className="text-base font-semibold tracking-[-0.01em]">Extracting invoice details</h2>
          <p className="mt-1 text-sm leading-6 text-neutral-600">
            The invoice is saved. The model is reading it now, which usually takes 15-60
            seconds on a local CPU. This page updates automatically.
          </p>
          <p className="mt-2 text-xs tabular-nums text-neutral-500">
            Elapsed: {elapsed}s
          </p>
        </div>
      </div>
    </section>
  );
}

function extractionNoticeTitle(invoice) {
  if (invoice.extraction_mode === "ai") return "AI extraction.";
  if (invoice.extraction_mode === "local_fallback") return "Fallback extraction.";
  if (invoice.extraction_mode === "manual") return "Manual entry required.";
  return "Demo extraction.";
}

export default function InvoiceReviewPage() {
  const [health, setHealth] = useState(null);
  const [recent, setRecent] = useState([]);
  const [recentLoading, setRecentLoading] = useState(true);
  const [loadingInvoiceId, setLoadingInvoiceId] = useState(null);
  const [backendError, setBackendError] = useState("");

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  const [invoice, setInvoice] = useState(null);
  const [form, setForm] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [processingStartedAt, setProcessingStartedAt] = useState(null);

  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [saveNotice, setSaveNotice] = useState("");

  const [reviewing, setReviewing] = useState(false);
  const [reviewError, setReviewError] = useState("");

  const workspaceRef = useRef(null);
  const currentInvoiceId = invoice?.id;

  useEffect(() => {
    let cancelled = false;

    async function loadInitialData() {
      const [healthResult, listResult] = await Promise.allSettled([
        getHealth(),
        listInvoices(),
      ]);
      if (cancelled) return;

      if (healthResult.status === "fulfilled") {
        setHealth(healthResult.value);
      }

      if (listResult.status === "fulfilled") {
        setRecent(listResult.value);
      } else {
        setBackendError(listResult.reason?.message || "Could not load recent invoices.");
      }

      if (healthResult.status === "rejected" && listResult.status === "rejected") {
        setBackendError(
          healthResult.reason?.message ||
            "Unable to reach the InvoiceCheck service.",
        );
      }
      setRecentLoading(false);
    }

    loadInitialData();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (currentInvoiceId && workspaceRef.current) {
      workspaceRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [currentInvoiceId]);

  const isProcessing = invoice?.extraction_mode === "processing";
  const pendingInvoiceId = isProcessing ? invoice.id : null;

  // Uploads return immediately; extraction finishes in a background task on the server.
  useEffect(() => {
    if (!pendingInvoiceId) return undefined;

    let cancelled = false;
    let attempts = 0;
    let timer = null;

    async function poll() {
      attempts += 1;
      try {
        const fresh = await getInvoice(pendingInvoiceId);
        if (cancelled) return;
        if (fresh.extraction_mode !== "processing") {
          applyInvoice(fresh);
          await refreshRecent();
          return;
        }
      } catch {
        // Transient failures are ignored; polling continues until the server answers.
      }
      if (!cancelled && attempts < 120) timer = setTimeout(poll, 2000);
    }

    timer = setTimeout(poll, 1000);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [pendingInvoiceId]);

  function applyInvoice(nextInvoice) {
    setInvoice(nextInvoice);
    setForm(invoiceToForm(nextInvoice));
    setDirty(false);
    setUploadError("");
    setSaveError("");
    setSaveNotice("");
    setReviewError("");
    setBackendError("");
  }

  async function refreshRecent() {
    try {
      const invoices = await listInvoices();
      setRecent(invoices);
    } catch (error) {
      setBackendError(error.message);
    }
  }

  function handleSelectFile(file) {
    const error = validateFile(file);
    if (error) {
      setSelectedFile(null);
      setUploadError(error);
      return;
    }
    setSelectedFile(file);
    setUploadError("");
  }

  function handleRemoveFile() {
    setSelectedFile(null);
    setUploadError("");
  }

  async function handleUpload() {
    if (!selectedFile) return;
    if (
      dirty &&
      !window.confirm(
        "The current invoice has unsaved changes. Uploading a new invoice will discard them. Continue?",
      )
    ) {
      return;
    }

    setUploading(true);
    setUploadError("");
    try {
      const processedInvoice = await uploadInvoice(selectedFile);
      setProcessingStartedAt(Date.now());
      applyInvoice(processedInvoice);
      setSelectedFile(null);
      await refreshRecent();
    } catch (error) {
      setUploadError(error.message);
    } finally {
      setUploading(false);
    }
  }

  function handleFieldChange(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
    setDirty(true);
    setSaveError("");
    setSaveNotice("");
  }

  function handleLineItemChange(index, field, value) {
    setForm((current) => ({
      ...current,
      line_items: current.line_items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [field]: value } : item,
      ),
    }));
    setDirty(true);
    setSaveError("");
    setSaveNotice("");
  }

  function handleAddLineItem() {
    setForm((current) => ({
      ...current,
      line_items: [...current.line_items, emptyLineItem()],
    }));
    setDirty(true);
    setSaveError("");
    setSaveNotice("");
  }

  function handleRemoveLineItem(index) {
    setForm((current) => ({
      ...current,
      line_items: current.line_items.filter((_, itemIndex) => itemIndex !== index),
    }));
    setDirty(true);
    setSaveError("");
    setSaveNotice("");
  }

  async function handleSave() {
    if (!invoice || !form || !dirty || saving || invoice.extraction_mode === "processing") {
      return;
    }

    setSaving(true);
    setSaveError("");
    setSaveNotice("");
    const wasReviewed = invoice.review_status === "reviewed";

    try {
      const updated = await updateInvoice(invoice.id, updatePayload(form));
      setInvoice(updated);
      setForm(invoiceToForm(updated));
      setDirty(false);
      setSaveNotice(
        wasReviewed
          ? "Changes saved. The invoice has been reopened for review."
          : "Changes saved. Verification results have been updated.",
      );
      await refreshRecent();
    } catch (error) {
      setSaveError(error.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleMarkReviewed() {
    if (!invoice || reviewing || dirty || invoice.extraction_mode === "processing") return;

    setReviewing(true);
    setReviewError("");
    try {
      const updated = await markInvoiceReviewed(invoice.id);
      setInvoice(updated);
      await refreshRecent();
    } catch (error) {
      setReviewError(error.message);
    } finally {
      setReviewing(false);
    }
  }

  async function handleSelectRecent(invoiceId) {
    if (invoiceId === invoice?.id) return;
    if (
      dirty &&
      !window.confirm(
        "The current invoice has unsaved changes. Opening another invoice will discard them. Continue?",
      )
    ) {
      return;
    }

    setLoadingInvoiceId(invoiceId);
    setBackendError("");
    try {
      const selectedInvoice = await getInvoice(invoiceId);
      applyInvoice(selectedInvoice);
    } catch (error) {
      setBackendError(error.message);
    } finally {
      setLoadingInvoiceId(null);
    }
  }

  const notice = invoice ? extractionNotice(invoice) : null;

  return (
    <main className="mx-auto max-w-[1180px] px-5 pb-16 pt-9 sm:px-8 sm:pt-11">
      <div className="max-w-2xl">
        <h1 className="text-3xl font-semibold tracking-[-0.035em] text-ink sm:text-[34px]">
          Invoice Review
        </h1>
        <p className="mt-2 text-sm leading-6 text-neutral-600 sm:text-[15px]">
          Upload an invoice to extract and verify its details.
        </p>
      </div>

      {backendError && (
        <div
          role="alert"
          className="mt-6 flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
        >
          <span>{backendError}</span>
          <button
            type="button"
            onClick={() => setBackendError("")}
            className="self-start text-xs font-medium underline underline-offset-2 sm:self-auto"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="mt-7">
        <UploadPanel
          file={selectedFile}
          onSelectFile={handleSelectFile}
          onRemoveFile={handleRemoveFile}
          onUpload={handleUpload}
          uploading={uploading}
          error={uploadError}
          aiConfigured={health?.ai_configured}
        />
      </div>

      {invoice && form && (
        <div ref={workspaceRef} className="scroll-mt-24">
          {notice && (
            <div className="mt-7 rounded-xl border border-line bg-white px-4 py-3.5 shadow-card">
              <div className="flex gap-3">
                <span
                  className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-neutral-400"
                  aria-hidden="true"
                />
                <p className="text-sm leading-6 text-neutral-600">
                  <span className="font-medium text-neutral-800">
                    {extractionNoticeTitle(invoice)}
                  </span>{" "}
                  {notice}
                </p>
              </div>
            </div>
          )}

          <div className="mt-7 grid items-start gap-6 xl:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
            <div className="order-2 min-w-0 xl:sticky xl:top-[92px] xl:order-1">
              <DocumentPreview invoice={invoice} />
            </div>
            <div className="order-1 min-w-0 xl:order-2">
              {isProcessing ? (
                <ProcessingPanel startedAt={processingStartedAt} />
              ) : (
                <ExtractionForm
                  form={form}
                  onChange={handleFieldChange}
                  onLineItemChange={handleLineItemChange}
                  onAddLineItem={handleAddLineItem}
                  onRemoveLineItem={handleRemoveLineItem}
                  onSave={handleSave}
                  saving={saving}
                  dirty={dirty}
                  error={saveError}
                  notice={saveNotice}
                  reviewed={invoice.review_status === "reviewed"}
                />
              )}
            </div>
          </div>

          {!isProcessing && (
            <div className="mt-6 grid items-start gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,0.85fr)]">
              <VerificationResults invoice={invoice} />
              <ReviewPanel
                invoice={invoice}
                onMarkReviewed={handleMarkReviewed}
                reviewing={reviewing}
                error={reviewError}
                hasUnsavedChanges={dirty}
              />
            </div>
          )}
        </div>
      )}

      {!recentLoading && (
        <RecentInvoices
          invoices={recent}
          activeInvoiceId={invoice?.id}
          onSelect={handleSelectRecent}
          loadingInvoiceId={loadingInvoiceId}
        />
      )}

      <footer className="mt-12 border-t border-line pt-5">
        <p className="max-w-2xl text-xs leading-5 text-neutral-500">
          InvoiceCheck supports extraction and human verification. It does not approve,
          schedule or submit payments.
        </p>
      </footer>
    </main>
  );
}
