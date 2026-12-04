"""Deterministic invoice checks and application-level duplicate detection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoice import Invoice
from app.schemas.invoice import ValidationCheck
from app.services.text_utils import normalise_invoice_number, normalise_vendor_name


MONEY_TOLERANCE = Decimal("0.02")
ZERO = Decimal("0.00")


@dataclass
class DuplicateMatch:
    invoice_id: int
    vendor_name: str | None
    invoice_number: str | None
    reason: str


def find_duplicate_invoice(
    db: Session,
    *,
    vendor_name: str | None,
    invoice_number: str | None,
    file_hash: str,
    exclude_invoice_id: int | None = None,
    before_invoice_id: int | None = None,
) -> DuplicateMatch | None:
    """Find likely duplicates using file hash or normalised vendor + invoice number.

    Only earlier invoices are considered when an existing record is revalidated.
    This keeps the warning on the later copy rather than re-flagging the original
    whenever its details are saved again.

    This only sees invoices recorded in this application. It cannot detect an
    invoice that was paid or recorded in the council's external payment system.
    """
    query = select(Invoice)
    if exclude_invoice_id is not None:
        query = query.where(Invoice.id != exclude_invoice_id)
    if before_invoice_id is not None:
        query = query.where(Invoice.id < before_invoice_id)
    invoices = list(db.scalars(query))

    for existing in invoices:
        if file_hash and existing.file_hash == file_hash:
            return DuplicateMatch(
                invoice_id=existing.id,
                vendor_name=existing.vendor_name,
                invoice_number=existing.invoice_number,
                reason="The same document file has already been uploaded.",
            )

    normalised_number = normalise_invoice_number(invoice_number)
    normalised_vendor = normalise_vendor_name(vendor_name)
    if not normalised_number or not normalised_vendor:
        return None

    best_match: DuplicateMatch | None = None
    best_similarity = 0.0
    for existing in invoices:
        existing_number = normalise_invoice_number(existing.invoice_number)
        existing_vendor = normalise_vendor_name(existing.vendor_name)
        if not existing_number or not existing_vendor:
            continue
        if normalised_number != existing_number:
            continue

        similarity = SequenceMatcher(None, normalised_vendor, existing_vendor).ratio()
        if similarity >= 0.9 and similarity > best_similarity:
            best_similarity = similarity
            best_match = DuplicateMatch(
                invoice_id=existing.id,
                vendor_name=existing.vendor_name,
                invoice_number=existing.invoice_number,
                reason=(
                    "The same vendor and invoice number already exist "
                    f"(invoice #{existing.id})."
                ),
            )

    return best_match


def validate_invoice(
    invoice: Any,
    *,
    duplicate: DuplicateMatch | None,
    extraction_warnings: list[str],
) -> tuple[list[ValidationCheck], str]:
    """Run checks without changing invoice values. Returns checks and overall status."""
    checks: list[ValidationCheck] = []
    line_items = list(getattr(invoice, "line_items", []))

    checks.append(_required_fields_check(invoice))
    checks.append(_invoice_date_check(invoice.invoice_date))
    checks.append(_due_date_check(invoice.invoice_date, invoice.due_date))
    checks.append(_currency_check(invoice.currency))
    checks.append(_line_items_check(line_items))
    checks.append(_subtotal_check(invoice, line_items))
    checks.append(_total_check(invoice))
    checks.append(_duplicate_check(invoice, duplicate))
    checks.append(_uncertainty_check(extraction_warnings))

    if duplicate is not None:
        overall = "potential_duplicate"
    elif any(check.status in {"failed", "warning"} for check in checks):
        overall = "needs_human_review"
    else:
        overall = "ready_for_clerk_review"

    return checks, overall


def _required_fields_check(invoice: Any) -> ValidationCheck:
    missing: list[str] = []
    if not _clean(invoice.vendor_name):
        missing.append("vendor name")
    if not _clean(invoice.invoice_number):
        missing.append("invoice number")
    if invoice.invoice_date is None:
        missing.append("invoice date")
    if invoice.total_amount is None:
        missing.append("total amount")

    if missing:
        return ValidationCheck(
            code="required_fields",
            label="Required fields",
            status="failed",
            message="Missing " + _join_readable(missing) + ". These values must be entered before review.",
        )
    return ValidationCheck(
        code="required_fields",
        label="Required fields",
        status="passed",
        message="Vendor name, invoice number, invoice date and total amount are present.",
    )


def _invoice_date_check(invoice_date: date | None) -> ValidationCheck:
    if invoice_date is None:
        return ValidationCheck(
            code="invoice_date",
            label="Invoice date",
            status="skipped",
            message="No invoice date is available to validate.",
        )
    if invoice_date > date.today():
        return ValidationCheck(
            code="invoice_date",
            label="Invoice date",
            status="warning",
            message=f"Invoice date {invoice_date.isoformat()} is in the future. Confirm it.",
        )
    return ValidationCheck(
        code="invoice_date",
        label="Invoice date",
        status="passed",
        message=f"Invoice date is {invoice_date.isoformat()}.",
    )


def _due_date_check(invoice_date: date | None, due_date: date | None) -> ValidationCheck:
    if due_date is None:
        return ValidationCheck(
            code="due_date",
            label="Due date",
            status="skipped",
            message="No due date was supplied; the due-date ordering check could not be performed.",
        )
    if invoice_date is None:
        return ValidationCheck(
            code="due_date",
            label="Due date",
            status="skipped",
            message="The due date cannot be compared because the invoice date is missing.",
        )
    if due_date < invoice_date:
        return ValidationCheck(
            code="due_date",
            label="Due date",
            status="failed",
            message=(
                f"Due date {due_date.isoformat()} is earlier than invoice date "
                f"{invoice_date.isoformat()}."
            ),
        )
    return ValidationCheck(
        code="due_date",
        label="Due date",
        status="passed",
        message="Due date is on or after the invoice date.",
    )


def _currency_check(currency: str | None) -> ValidationCheck:
    if not currency:
        return ValidationCheck(
            code="currency",
            label="Currency",
            status="warning",
            message="Currency was not extracted. Confirm it rather than assuming one.",
        )
    return ValidationCheck(
        code="currency",
        label="Currency",
        status="passed",
        message=f"Currency is recorded as {currency}.",
    )


def _line_items_check(line_items: list[Any]) -> ValidationCheck:
    if not line_items:
        return ValidationCheck(
            code="line_items",
            label="Line item calculations",
            status="warning",
            message="No line items were extracted. Check the original invoice and add them if present.",
        )

    incomplete: list[int] = []
    mismatches: list[str] = []
    for index, item in enumerate(line_items, start=1):
        if item.quantity is None or item.unit_price is None or item.line_total is None:
            incomplete.append(index)
            continue

        base = item.quantity * item.unit_price
        tax = item.tax if item.tax is not None else ZERO
        # Some suppliers include tax in the displayed line total, so accept either form.
        pre_tax_match = _within_tolerance(item.line_total, base)
        tax_inclusive_match = _within_tolerance(item.line_total, base + tax)
        if not (pre_tax_match or tax_inclusive_match):
            mismatches.append(
                f"line {index}: {item.quantity} × {_money(item.unit_price)} = "
                f"{_money(base)}, but the printed line total is {_money(item.line_total)}"
            )

    if mismatches:
        return ValidationCheck(
            code="line_items",
            label="Line item calculations",
            status="warning",
            message="A line item does not reconcile: " + "; ".join(mismatches) + ".",
        )
    if incomplete:
        return ValidationCheck(
            code="line_items",
            label="Line item calculations",
            status="warning",
            message=(
                f"{len(incomplete)} line item(s) have missing quantity, unit price or "
                "line total; the calculation cannot be checked."
            ),
        )
    return ValidationCheck(
        code="line_items",
        label="Line item calculations",
        status="passed",
        message=f"All {len(line_items)} line item calculations reconcile.",
    )


def _subtotal_check(invoice: Any, line_items: list[Any]) -> ValidationCheck:
    if invoice.subtotal is None:
        return ValidationCheck(
            code="subtotal",
            label="Subtotal",
            status="skipped",
            message="No subtotal was extracted, so it cannot be compared with the line items.",
        )
    totals = [item.line_total for item in line_items if item.line_total is not None]
    if not totals or len(totals) != len(line_items):
        return ValidationCheck(
            code="subtotal",
            label="Subtotal",
            status="skipped",
            message="Line totals are incomplete, so the subtotal comparison was not performed.",
        )

    calculated = sum(totals, ZERO)
    if not _within_tolerance(invoice.subtotal, calculated):
        return ValidationCheck(
            code="subtotal",
            label="Subtotal",
            status="warning",
            message=(
                f"Line totals add up to {_money(calculated)}, but the printed subtotal is "
                f"{_money(invoice.subtotal)}."
            ),
        )
    return ValidationCheck(
        code="subtotal",
        label="Subtotal",
        status="passed",
        message="Line totals add up to the printed subtotal.",
    )


def _total_check(invoice: Any) -> ValidationCheck:
    if invoice.subtotal is None or invoice.total_amount is None:
        return ValidationCheck(
            code="total_calculation",
            label="Total calculation",
            status="skipped",
            message="Subtotal or total amount is missing, so the total calculation was not checked.",
        )
    if invoice.tax_amount is None:
        return ValidationCheck(
            code="total_calculation",
            label="Total calculation",
            status="warning",
            message="Tax amount is missing, so the printed total could not be verified.",
        )

    additional = invoice.additional_charges if invoice.additional_charges is not None else ZERO
    discount = invoice.discount if invoice.discount is not None else ZERO
    expected = invoice.subtotal + invoice.tax_amount + additional - discount

    if not _within_tolerance(invoice.total_amount, expected):
        difference = invoice.total_amount - expected
        return ValidationCheck(
            code="total_calculation",
            label="Total calculation",
            status="failed",
            message=(
                f"Subtotal + tax + charges − discount is {_money(expected)}, but the printed "
                f"total is {_money(invoice.total_amount)} (difference {_money(difference)})."
            ),
        )
    return ValidationCheck(
        code="total_calculation",
        label="Total calculation",
        status="passed",
        message="Subtotal, tax, charges and discount reconcile with the printed total.",
    )


def _duplicate_check(invoice: Any, duplicate: DuplicateMatch | None) -> ValidationCheck:
    if duplicate:
        if "same document file" in duplicate.reason:
            message = (
                "Potential duplicate detected. This exact document has already been uploaded "
                f"as invoice #{duplicate.invoice_id}."
            )
        else:
            message = (
                "Potential duplicate detected. An invoice with the same vendor and invoice "
                f"number already exists in this application (invoice #{duplicate.invoice_id})."
            )
        return ValidationCheck(
            code="duplicate",
            label="Duplicate invoice",
            status="warning",
            message=message,
        )
    if not _clean(invoice.vendor_name) or not _clean(invoice.invoice_number):
        return ValidationCheck(
            code="duplicate",
            label="Duplicate invoice",
            status="skipped",
            message="The duplicate check needs both a vendor name and an invoice number.",
        )
    return ValidationCheck(
        code="duplicate",
        label="Duplicate invoice",
        status="passed",
        message="No matching vendor and invoice number found in this application.",
    )


def _uncertainty_check(extraction_warnings: list[str]) -> ValidationCheck:
    if extraction_warnings:
        message = extraction_warnings[0]
        if len(extraction_warnings) > 1:
            message += f" ({len(extraction_warnings) - 1} more extraction note(s).)"
        return ValidationCheck(
            code="extraction_uncertainty",
            label="Extraction certainty",
            status="warning",
            message=message,
        )
    return ValidationCheck(
        code="extraction_uncertainty",
        label="Extraction certainty",
        status="passed",
        message="No OCR or extraction uncertainty notes were recorded.",
    )


def _within_tolerance(left: Decimal, right: Decimal) -> bool:
    return abs(left - right) <= MONEY_TOLERANCE


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _clean(value: str | None) -> str:
    return value.strip() if value else ""


def _join_readable(values: list[str]) -> str:
    if len(values) == 1:
        return values[0]
    if len(values) == 2:
        return f"{values[0]} and {values[1]}"
    return ", ".join(values[:-1]) + ", and " + values[-1]
