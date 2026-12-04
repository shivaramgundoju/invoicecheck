"""Invoice upload, retrieval, correction and review endpoints."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from urllib.parse import quote

from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database.database import SessionLocal, get_db
from app.models.invoice import DocumentBlob, Invoice, LineItem, utc_now
from app.schemas.invoice import (
    InvoiceResponse,
    InvoiceUpdate,
    LineItemResponse,
    ValidationCheck,
)
from app.services.ai_extractor import ExtractionOutcome, extract_invoice_fields
from app.services.document_processor import extract_document_bytes
from app.services.text_utils import format_money, format_quantity, parse_date
from app.services.validation_service import (
    DuplicateMatch,
    find_duplicate_invoice,
    validate_invoice,
)


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/invoices", tags=["invoices"])

ALLOWED_IMAGE_FORMATS = {".jpg": {"JPEG"}, ".jpeg": {"JPEG"}, ".png": {"PNG"}}


@router.post("/upload", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
async def upload_invoice(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    original_name = Path(file.filename or "invoice").name[:255]
    extension = Path(original_name).suffix.lower()

    if extension not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Upload a PDF, JPG or PNG file.",
        )

    content = await file.read(settings.max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"The file is larger than the {settings.max_upload_bytes // (1024 * 1024)} MB limit.",
        )

    _verify_file_content(content, extension)
    file_hash = hashlib.sha256(content).hexdigest()
    stored_name = f"{uuid.uuid4().hex}{extension}"
    media_type = _media_type_for_extension(extension)

    # Extraction and validation are slow with a local model, so the record is created
    # immediately in a "processing" state and filled in by a background task. This keeps
    # the upload response fast and the event loop (health checks, listings) responsive.
    try:
        invoice = Invoice(
            file_name=original_name,
            stored_file_name=stored_name,
            # Legacy column: documents now live in the documents table, so there is
            # no path on disk. Older rows still populate it and are served from there.
            file_path="",
            # Use the verified extension, not the client-provided content type, so the
            # preview endpoint never serves a document as a different media type.
            file_type=media_type,
            file_size=len(content),
            file_hash=file_hash,
            extraction_mode="processing",
            text_source="pending",
            overall_status="processing",
        )
        db.add(invoice)
        db.flush()
        db.add(
            DocumentBlob(
                invoice_id=invoice.id,
                stored_name=stored_name,
                content_type=media_type,
                data=content,
            )
        )
        db.commit()
        db.refresh(invoice)
    except Exception as exc:
        logger.exception("Invoice upload could not be saved")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invoice processing failed. The file was not saved. Please try again.",
        ) from exc

    background_tasks.add_task(_process_invoice, invoice.id)
    return _to_response(invoice)


@router.get("", response_model=list[InvoiceResponse])
def list_invoices(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[InvoiceResponse]:
    invoices = list(
        db.scalars(select(Invoice).order_by(Invoice.created_at.desc()).limit(limit))
    )
    return [_to_response(invoice) for invoice in invoices]


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)) -> InvoiceResponse:
    invoice = _get_invoice_or_404(db, invoice_id)
    return _to_response(invoice)


@router.put("/{invoice_id}", response_model=InvoiceResponse)
def update_invoice(
    invoice_id: int,
    payload: InvoiceUpdate,
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    invoice = _get_invoice_or_404(db, invoice_id)

    for field in (
        "vendor_name",
        "vendor_address",
        "invoice_number",
        "invoice_date",
        "due_date",
        "purchase_order_number",
        "currency",
        "subtotal",
        "tax_amount",
        "additional_charges",
        "discount",
        "total_amount",
    ):
        setattr(invoice, field, getattr(payload, field))

    invoice.line_items.clear()
    for position, item in enumerate(payload.line_items):
        invoice.line_items.append(
            LineItem(
                position=position,
                description=item.description.strip(),
                quantity=item.quantity,
                unit_price=item.unit_price,
                tax=item.tax,
                line_total=item.line_total,
            )
        )

    duplicate = find_duplicate_invoice(
        db,
        vendor_name=invoice.vendor_name,
        invoice_number=invoice.invoice_number,
        file_hash=invoice.file_hash,
        exclude_invoice_id=invoice.id,
        before_invoice_id=invoice.id,
    )
    db.flush()
    _refresh_validation(invoice, duplicate)

    # A correction after sign-off means a person needs to review the invoice again.
    invoice.review_status = "pending_review"
    invoice.reviewed_at = None
    db.commit()
    db.refresh(invoice)
    return _to_response(invoice)


@router.post("/{invoice_id}/review", response_model=InvoiceResponse)
def mark_invoice_reviewed(invoice_id: int, db: Session = Depends(get_db)) -> InvoiceResponse:
    invoice = _get_invoice_or_404(db, invoice_id)
    invoice.review_status = "reviewed"
    invoice.reviewed_at = utc_now()
    db.commit()
    db.refresh(invoice)
    return _to_response(invoice)


@router.get("/{invoice_id}/document")
def get_invoice_document(invoice_id: int, db: Session = Depends(get_db)) -> Response:
    invoice = _get_invoice_or_404(db, invoice_id)
    blob = db.scalar(select(DocumentBlob).where(DocumentBlob.invoice_id == invoice.id))
    disposition = f"inline; filename*=UTF-8''{quote(invoice.file_name)}"

    if blob is not None:
        return Response(
            content=blob.data,
            media_type=blob.content_type,
            headers={"Content-Disposition": disposition},
        )

    # Rows created before documents were stored in the database still have a file
    # on disk. Serve those so existing local records keep their preview.
    document_path = Path(invoice.file_path) if invoice.file_path else None
    if document_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="The original document is unavailable."
        )

    try:
        resolved = document_path.resolve()
        resolved.relative_to(settings.upload_dir.resolve())
    except (ValueError, OSError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="The original document is unavailable."
        )

    if not resolved.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="The original document file is missing."
        )

    return FileResponse(
        resolved,
        media_type=invoice.file_type,
        filename=invoice.file_name,
        content_disposition_type="inline",
    )


def _process_invoice(invoice_id: int) -> None:
    """Extract and validate a stored invoice outside the upload request.

    Runs in the threadpool because the LLM call is blocking. Uses its own session
    because the request session is already closed by the time this runs.
    """
    with SessionLocal() as db:
        invoice = db.get(Invoice, invoice_id)
        if not invoice or invoice.extraction_mode != "processing":
            return

        try:
            blob = db.scalar(select(DocumentBlob).where(DocumentBlob.invoice_id == invoice.id))
            if blob is None:
                raise RuntimeError("The original document is missing from the database.")
            extension = Path(blob.stored_name).suffix
            document = extract_document_bytes(blob.data, extension)
            extraction = extract_invoice_fields(document.text, document.warnings)

            warnings = list(extraction.warnings)
            invoice.extraction_mode = extraction.mode
            invoice.text_source = document.source
            invoice.ocr_confidence = document.ocr_confidence
            _apply_extraction(invoice, extraction, warnings)
            invoice.extraction_warnings_json = json.dumps(_dedupe(warnings))
            db.flush()

            duplicate = find_duplicate_invoice(
                db,
                vendor_name=invoice.vendor_name,
                invoice_number=invoice.invoice_number,
                file_hash=invoice.file_hash,
                exclude_invoice_id=invoice.id,
            )
            _refresh_validation(invoice, duplicate)
            db.commit()
        except Exception:
            logger.exception("Invoice background processing failed for id=%s", invoice_id)
            db.rollback()
            failed = db.get(Invoice, invoice_id)
            if failed:
                failed.extraction_mode = "failed"
                failed.overall_status = "needs_human_review"
                failed.extraction_warnings_json = json.dumps(
                    [
                        "Invoice processing failed. Enter the details manually from the "
                        "original document or upload it again."
                    ]
                )
                db.commit()


def _get_invoice_or_404(db: Session, invoice_id: int) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    return invoice


def _verify_file_content(content: bytes, extension: str) -> None:
    if extension == ".pdf":
        if not content.startswith(b"%PDF"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The file does not look like a valid PDF.",
            )
        return

    try:
        with Image.open(io.BytesIO(content)) as image:
            image_format = image.format
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The file does not look like a valid JPG or PNG image.",
        ) from exc

    if image_format not in ALLOWED_IMAGE_FORMATS.get(extension, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The image format does not match its file extension.",
        )


def _media_type_for_extension(extension: str) -> str:
    return {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }.get(extension, "application/octet-stream")


def _apply_extraction(invoice: Invoice, outcome: ExtractionOutcome, warnings: list[str]) -> None:
    fields = outcome.fields
    invoice.vendor_name = fields.vendor_name
    invoice.vendor_address = fields.vendor_address
    invoice.invoice_number = fields.invoice_number
    invoice.purchase_order_number = fields.purchase_order_number
    invoice.currency = fields.currency
    invoice.subtotal = fields.subtotal
    invoice.tax_amount = fields.tax_amount
    invoice.additional_charges = fields.additional_charges
    invoice.discount = fields.discount
    invoice.total_amount = fields.total_amount

    invoice.invoice_date, date_warning = parse_date(fields.invoice_date)
    if date_warning:
        warnings.append(f"Invoice date: {date_warning}")
    invoice.due_date, due_warning = parse_date(fields.due_date)
    if due_warning:
        warnings.append(f"Due date: {due_warning}")

    for position, item in enumerate(fields.line_items):
        invoice.line_items.append(
            LineItem(
                position=position,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                tax=item.tax,
                line_total=item.line_total,
            )
        )


def _refresh_validation(invoice: Invoice, duplicate: DuplicateMatch | None) -> None:
    warnings = _load_json_list(invoice.extraction_warnings_json)
    checks, overall = validate_invoice(
        invoice, duplicate=duplicate, extraction_warnings=warnings
    )
    invoice.overall_status = overall
    invoice.validation_results_json = json.dumps([check.model_dump() for check in checks])
    invoice.duplicate_of_id = duplicate.invoice_id if duplicate else None


def _to_response(invoice: Invoice) -> InvoiceResponse:
    checks = _load_json_list(invoice.validation_results_json)
    warnings = _load_json_list(invoice.extraction_warnings_json)
    return InvoiceResponse(
        id=invoice.id,
        vendor_name=invoice.vendor_name,
        vendor_address=invoice.vendor_address,
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        due_date=invoice.due_date,
        purchase_order_number=invoice.purchase_order_number,
        currency=invoice.currency,
        subtotal=format_money(invoice.subtotal),
        tax_amount=format_money(invoice.tax_amount),
        additional_charges=format_money(invoice.additional_charges),
        discount=format_money(invoice.discount),
        total_amount=format_money(invoice.total_amount),
        line_items=[
            LineItemResponse(
                id=item.id,
                description=item.description,
                quantity=format_quantity(item.quantity),
                unit_price=format_money(item.unit_price),
                tax=format_money(item.tax),
                line_total=format_money(item.line_total),
            )
            for item in invoice.line_items
        ],
        overall_status=invoice.overall_status,
        review_status=invoice.review_status,
        duplicate_of_id=invoice.duplicate_of_id,
        validation_results=[ValidationCheck.model_validate(check) for check in checks],
        extraction_warnings=warnings,
        extraction_mode=invoice.extraction_mode,
        extraction_label=_extraction_label(invoice.extraction_mode),
        text_source=invoice.text_source,
        ocr_confidence=invoice.ocr_confidence,
        document_url=f"{settings.api_prefix}/invoices/{invoice.id}/document",
        file_name=invoice.file_name,
        file_type=invoice.file_type,
        file_size=invoice.file_size,
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
        reviewed_at=invoice.reviewed_at,
    )


def _extraction_label(mode: str) -> str:
    labels = {
        "processing": "Processing - extraction in progress",
        "failed": "Processing failed",
        "ai": "AI extraction",
        "demo_parser": "Demo mode - local parser (no AI key configured)",
        "local_fallback": "Local fallback (AI extraction unavailable)",
        "manual": "Manual entry (no machine-readable text)",
    }
    return labels.get(mode, mode)


def _load_json_list(value: str | None) -> list:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return []
    return parsed if isinstance(parsed, list) else []


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result
