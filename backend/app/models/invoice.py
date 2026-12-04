"""Database models for invoices and their line items."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    vendor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vendor_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    invoice_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    purchase_order_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    currency: Mapped[Optional[str]] = mapped_column(String(12), nullable=True)
    subtotal: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    tax_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    additional_charges: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    discount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    total_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)

    overall_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="needs_human_review"
    )
    review_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_review")
    validation_results_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    extraction_warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    extraction_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="demo_parser")
    text_source: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    duplicate_of_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    line_items: Mapped[list["LineItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", order_by="LineItem.position"
    )


class DocumentBlob(Base):
    """The original uploaded document.

    Stored in the database rather than on disk so the API keeps working on hosts
    without a persistent disk: files survive redeploys, restarts and spin-downs.
    Documents are capped by MAX_UPLOAD_MB, so the row stays small.
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), unique=True, index=True
    )
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)


class LineItem(Base):
    __tablename__ = "line_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 3), nullable=True)
    unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    tax: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    line_total: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)

    invoice: Mapped[Invoice] = relationship(back_populates="line_items")
