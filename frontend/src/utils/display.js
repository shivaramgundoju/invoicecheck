export const MAX_FILE_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"];

export function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function fileExtension(fileName) {
  const dot = fileName.lastIndexOf(".");
  return dot === -1 ? "" : fileName.slice(dot).toLowerCase();
}

export function formatMoney(amount, currency) {
  if (amount === null || amount === undefined || amount === "") return "—";
  const numeric = Number(amount);
  if (!Number.isFinite(numeric)) {
    return currency ? `${currency} ${amount}` : String(amount);
  }

  if (currency && /^[A-Za-z]{3}$/.test(currency)) {
    try {
      return new Intl.NumberFormat("en-GB", {
        style: "currency",
        currency: currency.toUpperCase(),
        currencyDisplay: "code",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(numeric);
    } catch {
      // Fall back to a plain label for non-ISO currency strings.
    }
  }

  return new Intl.NumberFormat("en-GB", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(numeric);
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export const overallStatusMap = {
  processing: {
    label: "Processing",
    dotClass: "bg-sky-500",
    detail:
      "The invoice has been saved and its details are still being extracted. Results appear here automatically.",
  },
  ready_for_clerk_review: {
    label: "Ready for Clerk Review",
    dotClass: "bg-emerald-500",
    detail:
      "No validation issues were detected. A clerk still needs to compare the invoice with the original document.",
  },
  needs_human_review: {
    label: "Needs Human Review",
    dotClass: "bg-amber-500",
    detail:
      "One or more fields need attention. Compare the highlighted checks with the original document before continuing.",
  },
  potential_duplicate: {
    label: "Potential Duplicate",
    dotClass: "bg-amber-500",
    detail:
      "An invoice with matching details may already exist in this workspace. Resolve the duplicate before continuing.",
  },
};

export const validationStatusMap = {
  passed: {
    label: "Passed",
    dotClass: "bg-emerald-500",
    textClass: "text-neutral-500",
  },
  warning: {
    label: "Review",
    dotClass: "bg-amber-500",
    textClass: "text-amber-700",
  },
  failed: {
    label: "Failed",
    dotClass: "bg-red-500",
    textClass: "text-red-700",
  },
  skipped: {
    label: "Not checked",
    dotClass: "bg-neutral-300",
    textClass: "text-neutral-500",
  },
};

export function overallStatusInfo(status) {
  return overallStatusMap[status] || overallStatusMap.needs_human_review;
}

export function validationStatusInfo(status) {
  return validationStatusMap[status] || validationStatusMap.skipped;
}

export function textSourceLabel(source) {
  return (
    {
      pending: "Pending extraction",
      pdf_text: "PDF text",
      ocr_image: "OCR from image",
      ocr_pdf: "OCR from scanned PDF",
      none: "No readable text",
    }[source] || source
  );
}
