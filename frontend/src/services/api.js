const configuredBaseUrl =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

export const API_BASE_URL = configuredBaseUrl.replace(/\/+$/, "");
const API_ORIGIN = API_BASE_URL.replace(/\/api$/, "");

export class ApiError extends Error {
  constructor(message, status = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function validationMessage(detail) {
  if (!Array.isArray(detail)) {
    return typeof detail === "string" ? detail : null;
  }

  const messages = detail
    .map((item) => {
      const location = Array.isArray(item.loc)
        ? item.loc.filter((part) => part !== "body").join(".")
        : "";
      return location ? `${location}: ${item.msg}` : item.msg;
    })
    .filter(Boolean);

  return messages.join(" ");
}

async function request(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    throw new ApiError(
      "Unable to reach the InvoiceCheck service. Check that the backend is running and try again.",
    );
  }

  let body = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    body = await response.json().catch(() => null);
  }

  if (!response.ok) {
    const detail = validationMessage(body?.detail) || body?.message;
    throw new ApiError(
      detail || `The request failed with status ${response.status}.`,
      response.status,
    );
  }

  return body;
}

export function getHealth() {
  return request("/health");
}

export function listInvoices(limit = 25) {
  return request(`/invoices?limit=${limit}`);
}

export function getInvoice(invoiceId) {
  return request(`/invoices/${invoiceId}`);
}

export function uploadInvoice(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/invoices/upload", {
    method: "POST",
    body: formData,
  });
}

export function updateInvoice(invoiceId, invoice) {
  return request(`/invoices/${invoiceId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(invoice),
  });
}

export function markInvoiceReviewed(invoiceId) {
  return request(`/invoices/${invoiceId}/review`, { method: "POST" });
}

export function documentUrl(path) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_ORIGIN}${path}`;
}
