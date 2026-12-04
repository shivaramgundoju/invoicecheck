"""Pydantic schemas for extraction, updates and API responses."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _parse_decimal(value: object) -> object:
    """Accept formatted money from an LLM without changing its value."""
    if value is None or isinstance(value, (int, float, Decimal)):
        return value
    if not isinstance(value, str):
        return value

    cleaned = value.strip()
    if not cleaned:
        return None
    negative = cleaned.startswith("(") and cleaned.endswith(")")
    if negative:
        cleaned = cleaned[1:-1]
    cleaned = cleaned.replace(",", "").replace(" ", "")
    for symbol in ("£", "$", "€", "¥"):
        cleaned = cleaned.replace(symbol, "")
    cleaned = cleaned.rstrip("%")
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        # Let Pydantic report the original value as invalid.
        return value
    return -number if negative else number


class LineItemExtraction(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    description: str = ""
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    tax: Decimal | None = None
    line_total: Decimal | None = None

    @field_validator("description", mode="before")
    @classmethod
    def clean_description(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("quantity", "unit_price", "tax", "line_total", mode="before")
    @classmethod
    def clean_numbers(cls, value: object) -> object:
        return _parse_decimal(value)

    @field_validator("description")
    @classmethod
    def limit_description(cls, value: str) -> str:
        return value[:2000]


class InvoiceExtraction(BaseModel):
    """The exact structure expected from the LLM before database conversion."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    vendor_name: str | None = None
    vendor_address: str | None = None
    invoice_number: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    purchase_order_number: str | None = None
    currency: str | None = None
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    additional_charges: Decimal | None = None
    discount: Decimal | None = None
    total_amount: Decimal | None = None
    line_items: list[LineItemExtraction] = Field(default_factory=list)

    @field_validator(
        "vendor_name",
        "vendor_address",
        "invoice_number",
        "invoice_date",
        "due_date",
        "purchase_order_number",
        "currency",
        mode="before",
    )
    @classmethod
    def clean_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("subtotal", "tax_amount", "additional_charges", "discount", "total_amount", mode="before")
    @classmethod
    def clean_money(cls, value: object) -> object:
        return _parse_decimal(value)


class LineItemUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(default="", max_length=2000)
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    tax: Decimal | None = None
    line_total: Decimal | None = None

    @field_validator("description", mode="before")
    @classmethod
    def clean_description(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("quantity", "unit_price", "tax", "line_total", mode="before")
    @classmethod
    def clean_numbers(cls, value: object) -> object:
        return _parse_decimal(value)


class InvoiceUpdate(BaseModel):
    """Fields a clerk may correct. Status fields are server-owned."""

    model_config = ConfigDict(str_strip_whitespace=True)

    vendor_name: str | None = Field(default=None, max_length=255)
    vendor_address: str | None = Field(default=None, max_length=4000)
    invoice_number: str | None = Field(default=None, max_length=120)
    invoice_date: date | None = None
    due_date: date | None = None
    purchase_order_number: str | None = Field(default=None, max_length=120)
    currency: str | None = Field(default=None, max_length=12)
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    additional_charges: Decimal | None = None
    discount: Decimal | None = None
    total_amount: Decimal | None = None
    line_items: list[LineItemUpdate] = Field(default_factory=list)

    @field_validator(
        "vendor_name",
        "vendor_address",
        "invoice_number",
        "purchase_order_number",
        "currency",
        mode="before",
    )
    @classmethod
    def clean_blank_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("invoice_date", "due_date", mode="before")
    @classmethod
    def clean_date(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("subtotal", "tax_amount", "additional_charges", "discount", "total_amount", mode="before")
    @classmethod
    def clean_money(cls, value: object) -> object:
        return _parse_decimal(value)

    @field_validator("currency")
    @classmethod
    def normalise_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else None


ValidationStatus = Literal["passed", "warning", "failed", "skipped"]
OverallStatus = Literal[
    "processing",
    "ready_for_clerk_review",
    "needs_human_review",
    "potential_duplicate",
]


class ValidationCheck(BaseModel):
    code: str
    label: str
    status: ValidationStatus
    message: str


class LineItemResponse(BaseModel):
    id: int
    description: str
    quantity: str | None
    unit_price: str | None
    tax: str | None
    line_total: str | None


class InvoiceResponse(BaseModel):
    id: int
    vendor_name: str | None
    vendor_address: str | None
    invoice_number: str | None
    invoice_date: date | None
    due_date: date | None
    purchase_order_number: str | None
    currency: str | None
    subtotal: str | None
    tax_amount: str | None
    additional_charges: str | None
    discount: str | None
    total_amount: str | None
    line_items: list[LineItemResponse]

    overall_status: OverallStatus
    review_status: Literal["pending_review", "reviewed"]
    duplicate_of_id: int | None
    validation_results: list[ValidationCheck]
    extraction_warnings: list[str]

    extraction_mode: str
    extraction_label: str
    text_source: str
    ocr_confidence: float | None
    document_url: str
    file_name: str
    file_type: str
    file_size: int
    created_at: datetime
    updated_at: datetime
    reviewed_at: datetime | None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    ai_configured: bool
    ocr_configured: bool
    extraction_fallback: str
