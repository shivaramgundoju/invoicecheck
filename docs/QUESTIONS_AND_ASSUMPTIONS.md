# Questions and Assumptions

## Purpose

This document lists the questions I would ask the council before introducing this
prototype into a real accounts-payable process. I did not have access to council
stakeholders during the challenge, so the answers below are working assumptions for
the MVP, not confirmed requirements. They should be treated as risks to validate.

## Questions I would ask

| Area | Question | Current MVP assumption | Why the answer matters |
| --- | --- | --- | --- |
| Accepted formats | Which file types and layouts does the council actually receive? Are multi-page PDFs common? Are TIFF, HEIC, email attachments or scanned paper bundles accepted? | One invoice per PDF, JPG or PNG upload, up to 10 MB. Multi-page PDFs are supported. TIFF, HEIC and direct email intake are out of scope. | Each additional format and intake route changes document handling, storage and testing. |
| Volume and performance | How many invoices arrive per day or week, what is the peak volume, and how quickly must a clerk see results? | A synchronous request is acceptable for an MVP. The app processes one document at a time; the invoice list returns the latest 25 records. | High volume or strict service levels would require a background queue, progress updates, retries and capacity planning. |
| Currencies | Does the council pay suppliers only in GBP? Are foreign-currency invoices or exchange-rate conversions expected? | GBP is the primary currency. ISO currency codes are preserved as printed; there is no conversion or exchange-rate lookup. | Currency conversion and exchange-rate evidence would add a separate source of truth and new validation rules. |
| Scanned versus digital documents | What proportion of invoices are scans, and what quality can staff expect? Which languages appear? | PDFs with at least 60 characters of text use the PDF text layer. Other PDFs and images use Tesseract OCR with English text. Every extraction is editable. | OCR quality, language packs and acceptable error rates determine how much human review is needed. |
| Payment system integration | Which payment or ERP system is used? Is there an approved API, and can this app read historical paid invoices? | No integration. Duplicate checks only search invoices stored in this application. A clerk must check the external payment system separately. | Without the payment ledger, the app cannot prove whether an invoice has already been paid. |
| Duplicate rules | Is the invoice number unique per supplier? Which supplier-name variations are common? Should the same document uploaded twice be blocked or only warned about? | File SHA-256, or normalised supplier name plus normalised invoice number, produces a warning. Similar vendor names are compared with a 0.9 similarity threshold. The later upload is flagged, never automatically rejected. | Supplier numbering conventions and false-positive tolerance must be agreed with finance staff. |
| Data privacy | May supplier bank details, addresses and invoice content be sent to a third-party LLM provider? What data-processing agreement, residency or redaction is required? | In production, text is sent to the configured OpenAI-compatible provider only when `LLM_API_KEY` is set. The demo parser runs locally. Uploaded files and extracted data are stored on the local server without redaction or authentication. | This is not suitable for real personal or financial data until privacy, security and provider reviews are complete. |
| Document retention | How long must original documents, OCR text, corrections and review records be retained? Are deletion and subject-access requests required? | Files remain under `backend/uploads/` and records remain in SQLite indefinitely. There is no delete endpoint or retention job. | Statutory retention and audit rules require explicit policies, deletion workflows and backups. |
| Human approval | Who is authorised to sign off an invoice? Is "Mark as Reviewed" an approval, a data-quality check, or both? What audit trail is required? | Marking as reviewed is a human data-quality acknowledgement only. It does not approve, schedule or make a payment. There are no user roles, identities or audit identities. | Approval responsibilities and separation of duties cannot be represented securely without authentication and an audit model. |
| Purchase orders | Should invoice values be matched against purchase orders or goods-receipt records? | The purchase order number is extracted and displayed, but no PO matching is performed. | PO matching would need trusted source data and new validation rules. |
| Tax and rounding | What rounding tolerance is acceptable, and do line totals include tax? | Financial values use `Decimal` with a 0.02 tolerance. A line total may match quantity × unit price, or quantity × unit price + tax. | Different supplier layouts and VAT treatments can otherwise create false warnings. |
| Corrections and audit | Must the original extraction be kept when a clerk edits a field? Who should see the change history? | The current record is updated in place. Saving a correction reopens a reviewed invoice, but the previous extracted value is not retained as a separate audit event. | Regulated processes usually require an immutable change history. |
| Dates | Which date formats are used by the council's suppliers? How should ambiguous `DD/MM` versus `MM/DD` values be resolved? | Ambiguous numeric dates are left blank with a warning. Clear textual and ISO dates are normalised to `YYYY-MM-DD`. | Guessing an ambiguous date could produce a false validation result. |
| Failure handling | What should a clerk see if the OCR engine or LLM is unavailable? Should documents be queued and retried? | The document is still saved when text cannot be read, and the record is put into manual-entry mode. LLM failures fall back to a clearly labelled local parser. | Production support needs retry, notification and incident procedures. |
| Deployment and backups | Where will the service run, who administers it, and what backups and monitoring are required? | Local development only. Render and Vercel are documented as target platforms but were not deployed or load-tested. SQLite and local uploads are not durable across a stateless hosting instance. | The chosen hosting model affects database durability, file storage, secrets, backups and cost. |
| Accessibility and users | Does the council require WCAG conformance, specific browsers or assistive-technology support? | Semantic HTML, labelled fields and keyboard-reachable controls are used, but no formal WCAG audit has been completed. | Public-sector accessibility obligations may require formal testing and remediation. |
| Authentication | Who may open invoices, and should suppliers or departments be isolated from one another? | The MVP has no login, user roles or tenant separation. | Real invoice data and approvals require access control and auditability. |

## Assumptions used in this MVP

1. The council is UK-based and most invoices are denominated in GBP.
2. One invoice is uploaded per file; a multi-page PDF may contain one invoice.
3. The demonstration uses synthetic suppliers and amounts only.
4. A clerk remains responsible for comparing every extracted value with the original
   document.
5. The application should warn about duplicates, not block uploads or payments.
6. Duplicate detection is limited to records held in this application. It cannot see
   the council's payment ledger.
7. Missing or ambiguous data is left blank or marked as unchecked, rather than guessed.
8. The app is a review aid, not an approval or payment system. No payment endpoints or
   automatic approvals exist.
9. The LLM is optional for local development. Without a key, a clearly labelled local
   rule parser demonstrates the extraction workflow using the real uploaded text.
10. A production deployment requires authentication, encryption, audit logging, a
    retention policy, durable file storage and a privacy review before real documents
    are processed.

## Deliberately out of scope

- Payment initiation or automatic approval.
- User accounts, roles, single sign-on and department-level permissions.
- Email or scanner inbox ingestion.
- ERP/payment-system integrations.
- Purchase-order matching and three-way matching.
- Foreign exchange and multi-currency conversion.
- Immutable audit history and electronic signatures.
- Automated deletion and retention schedules.
- Mobile applications and offline processing.
