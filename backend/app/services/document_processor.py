"""Choose PDF text extraction or OCR and return readable document text."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.config import settings
from app.services.ocr_service import OcrUnavailableError, extract_text_from_images
from app.services.pdf_extractor import PdfExtractionError, extract_pdf_text, render_pdf_pages


@dataclass
class DocumentText:
    text: str
    source: str
    warnings: list[str] = field(default_factory=list)
    ocr_confidence: float | None = None


def extract_document_bytes(content: bytes, extension: str) -> DocumentText:
    """Extract text from bytes held in the database.

    PyMuPDF and Tesseract both work on paths, so the bytes are written to a
    temporary file that is removed again immediately afterwards. The host's temp
    directory is writable even when the rest of the filesystem is not.
    """
    suffix = extension.lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
        handle.write(content)
        temp_path = handle.name
    try:
        return extract_document_text(temp_path, suffix)
    finally:
        Path(temp_path).unlink(missing_ok=True)


def extract_document_text(file_path: str | Path, extension: str) -> DocumentText:
    extension = extension.lower()

    if extension == ".pdf":
        return _extract_pdf(file_path)

    return _extract_image(file_path)


def _extract_pdf(file_path: str | Path) -> DocumentText:
    try:
        pdf_result = extract_pdf_text(file_path)
    except PdfExtractionError as exc:
        return DocumentText(text="", source="none", warnings=[str(exc)])

    if pdf_result.has_usable_text:
        return DocumentText(text=pdf_result.text, source="pdf_text")

    # A PDF with no usable text layer is treated as scanned. Render and OCR it.
    with tempfile.TemporaryDirectory(prefix="invoice-ocr-") as temp_dir:
        try:
            page_images = render_pdf_pages(file_path, temp_dir, zoom=settings.ocr_zoom)
        except PdfExtractionError as exc:
            return DocumentText(text="", source="none", warnings=[str(exc)])
        return _run_ocr(page_images, source="ocr_pdf")


def _extract_image(file_path: str | Path) -> DocumentText:
    return _run_ocr([str(file_path)], source="ocr_image")


def _run_ocr(image_paths: list[str], source: str) -> DocumentText:
    try:
        result = extract_text_from_images(image_paths)
    except OcrUnavailableError as exc:
        return DocumentText(
            text="",
            source="none",
            warnings=[str(exc)],
        )

    return DocumentText(
        text=result.text,
        source=source,
        warnings=result.warnings,
        ocr_confidence=result.confidence,
    )
