"""Tesseract OCR support for scanned invoices and image uploads."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps
from pytesseract import TesseractNotFoundError

from app.config import settings


class OcrUnavailableError(Exception):
    """Raised when Tesseract is not installed or cannot be started."""


def configure_tesseract() -> str | None:
    """Locate Tesseract once, including the standard Windows install location."""
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        return settings.tesseract_cmd

    discovered = shutil.which("tesseract")
    if discovered:
        pytesseract.pytesseract.tesseract_cmd = discovered
        return discovered

    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
        Path("C:/Program Files/Tesseract-OCR/tesseract.exe"),
        Path("/usr/bin/tesseract"),
        Path("/usr/local/bin/tesseract"),
    ]
    for candidate in candidates:
        if candidate.exists():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return str(candidate)
    return None


def is_ocr_available() -> bool:
    return configure_tesseract() is not None


@dataclass
class OcrResult:
    text: str
    confidence: float | None
    warnings: list[str] = field(default_factory=list)
    page_count: int = 0


def extract_text_from_images(image_paths: list[str]) -> OcrResult:
    if not image_paths:
        return OcrResult(text="", confidence=None, warnings=["No pages were available for OCR."])

    if not configure_tesseract():
        raise OcrUnavailableError(
            "Tesseract OCR is not installed or TESSERACT_CMD is not configured. "
            "The document was saved, but it must be entered manually."
        )

    page_texts: list[str] = []
    confidences: list[float] = []
    low_confidence_words = 0
    total_words = 0

    try:
        for index, image_path in enumerate(image_paths, start=1):
            with Image.open(image_path) as source:
                image = source.convert("L")
                image = ImageOps.autocontrast(image)
                if image.width < 1600:
                    scale = 1600 / image.width
                    image = image.resize(
                        (1600, int(image.height * scale)), Image.Resampling.LANCZOS
                    )

                page_text = pytesseract.image_to_string(image, config="--oem 3 --psm 6")
                data = pytesseract.image_to_data(
                    image, config="--oem 3 --psm 6", output_type=pytesseract.Output.DICT
                )

            page_texts.append(f"--- Page {index} ---\n{page_text.strip()}")

            for raw_confidence, word in zip(data.get("conf", []), data.get("text", [])):
                if not str(word).strip():
                    continue
                try:
                    confidence = float(raw_confidence)
                except (TypeError, ValueError):
                    continue
                if confidence < 0:
                    continue
                confidences.append(confidence)
                total_words += 1
                if confidence < 55:
                    low_confidence_words += 1
    except TesseractNotFoundError as exc:
        raise OcrUnavailableError(
            "Tesseract OCR could not be started. Check TESSERACT_CMD and try again."
        ) from exc
    except Exception as exc:
        raise OcrUnavailableError(f"OCR failed: {exc}") from exc

    combined_text = "\n\n".join(page_texts).strip()
    average_confidence = (
        round(sum(confidences) / len(confidences), 1) if confidences else None
    )
    warnings: list[str] = []

    if not combined_text or total_words == 0:
        warnings.append(
            "OCR did not find readable text. Enter the invoice details manually and "
            "compare them with the document."
        )
    else:
        low_ratio = low_confidence_words / max(total_words, 1)
        if average_confidence is not None and (average_confidence < 65 or low_ratio > 0.35):
            warnings.append(
                f"OCR confidence is low ({average_confidence:.0f}%). "
                "Check uncertain numbers and dates against the original document."
            )
        if total_words < 25:
            warnings.append(
                "Only a small amount of text was read by OCR. This invoice may be "
                "incomplete or poorly scanned."
            )

    return OcrResult(
        text=combined_text,
        confidence=average_confidence,
        warnings=warnings,
        page_count=len(image_paths),
    )
