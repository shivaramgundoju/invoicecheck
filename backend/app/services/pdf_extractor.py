"""Text extraction and page rendering for PDF invoices."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf


MIN_USABLE_TEXT_CHARACTERS = 60


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be opened or read."""


@dataclass
class PdfTextResult:
    text: str
    page_count: int
    has_usable_text: bool


def extract_pdf_text(file_path: str | Path) -> PdfTextResult:
    try:
        document = pymupdf.open(file_path)
    except Exception as exc:  # PyMuPDF raises several exception types for bad files.
        raise PdfExtractionError("The PDF could not be opened. It may be damaged.") from exc

    try:
        if document.needs_pass:
            raise PdfExtractionError("The PDF is password protected and cannot be read.")
        pages: list[str] = []
        for index, page in enumerate(document):
            page_text = page.get_text("text").strip()
            if page_text:
                pages.append(f"--- Page {index + 1} ---\n{page_text}")
        text = "\n\n".join(pages).strip()
        return PdfTextResult(
            text=text,
            page_count=len(document),
            has_usable_text=len(text) >= MIN_USABLE_TEXT_CHARACTERS,
        )
    finally:
        document.close()


def render_pdf_pages(file_path: str | Path, output_dir: str | Path, zoom: float = 2.0) -> list[str]:
    """Render every PDF page to PNG so Tesseract can read scanned pages."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    image_paths: list[str] = []

    try:
        document = pymupdf.open(file_path)
    except Exception as exc:
        raise PdfExtractionError("The PDF could not be opened for OCR.") from exc

    try:
        if document.needs_pass:
            raise PdfExtractionError("The PDF is password protected and cannot be read.")
        matrix = pymupdf.Matrix(zoom, zoom)
        for index, page in enumerate(document):
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            image_path = output_dir / f"page_{index + 1}.png"
            pixmap.save(image_path)
            image_paths.append(str(image_path))
        return image_paths
    finally:
        document.close()
