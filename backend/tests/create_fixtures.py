"""Generate six synthetic invoice fixtures used by the tests and verification log.

The documents contain fictional suppliers and amounts only. Run this from the
backend folder: .venv/Scripts/python.exe tests/create_fixtures.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.text_utils import format_money


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
PAGE_WIDTH = 595
PAGE_HEIGHT = 842


NORMAL_INVOICE = {
    "vendor_name": "Northstar Office Supplies Ltd",
    "vendor_address": "18 Kingsway Business Park, Leeds LS1 4AB",
    "invoice_number": "NS-2026-1042",
    "invoice_date": "18 February 2026",
    "due_date": "20 March 2026",
    "purchase_order_number": "PO-4417",
    "currency": "GBP",
    "items": [
        {"description": "Ergonomic task chairs", "quantity": 4, "unit_price": 310.00, "tax": 248.00, "line_total": 1240.00},
        {"description": "Height adjustable desks", "quantity": 2, "unit_price": 540.00, "tax": 216.00, "line_total": 1080.00},
    ],
    "subtotal": 2320.00,
    "tax_amount": 464.00,
    "additional_charges": 0.00,
    "discount": 0.00,
    "total_amount": 2784.00,
}

SCANNED_INVOICE = {
    "vendor_name": "Bramble & Co Facilities",
    "vendor_address": "7 Market Lane, Bristol BS1 2QT",
    "invoice_number": "BF-7719",
    "invoice_date": "2 March 2026",
    "due_date": "1 April 2026",
    "purchase_order_number": "PO-2208",
    "currency": "GBP",
    "items": [
        {"description": "Replacement door handles", "quantity": 6, "unit_price": 45.50, "tax": 54.60, "line_total": 273.00},
        {"description": "Fire door inspection", "quantity": 1, "unit_price": 180.00, "tax": 36.00, "line_total": 180.00},
    ],
    "subtotal": 453.00,
    "tax_amount": 90.60,
    "additional_charges": 0.00,
    "discount": 0.00,
    "total_amount": 543.60,
}

MISSING_NUMBER_INVOICE = {
    "vendor_name": "Westbridge Stationery Co.",
    "vendor_address": "44 College Road, Manchester M15 6AA",
    "invoice_number": None,
    "invoice_date": "10 January 2026",
    "due_date": "9 February 2026",
    "purchase_order_number": "PO-8830",
    "currency": "GBP",
    "items": [
        {"description": "A4 copier paper boxes", "quantity": 12, "unit_price": 24.50, "tax": 58.80, "line_total": 294.00},
        {"description": "Printer toner cartridges", "quantity": 3, "unit_price": 76.00, "tax": 45.60, "line_total": 228.00},
    ],
    "subtotal": 522.00,
    "tax_amount": 104.40,
    "additional_charges": 0.00,
    "discount": 0.00,
    "total_amount": 626.40,
}

INCORRECT_TOTALS_INVOICE = {
    "vendor_name": "Harbour Print Works Ltd",
    "vendor_address": "Unit 9, Dockside Estate, Liverpool L3 4BX",
    "invoice_number": "HP-5501",
    "invoice_date": "5 March 2026",
    "due_date": "4 April 2026",
    "purchase_order_number": "PO-3312",
    "currency": "GBP",
    "items": [
        {"description": "Conference brochures", "quantity": 500, "unit_price": 1.20, "tax": 120.00, "line_total": 600.00},
        {"description": "Vinyl banners", "quantity": 4, "unit_price": 100.00, "tax": 80.00, "line_total": 400.00},
    ],
    "subtotal": 1000.00,
    "tax_amount": 200.00,
    "additional_charges": 0.00,
    "discount": 0.00,
    # Deliberately incorrect: 1,000 + 200 = 1,200, not 1,350.
    "total_amount": 1350.00,
}

DUPLICATE_INVOICE = {
    **NORMAL_INVOICE,
    "vendor_name": "NORTHSTAR OFFICE SUPPLIES LIMITED",
    "invoice_number": "NS-2026-1042",
    "vendor_address": "18 Kingsway Business Park, Leeds LS1 4AB",
}

BLURRY_AMBIGUOUS_INVOICE = {
    "vendor_name": "Greenwich Building Repairs Ltd",
    "vendor_address": "2 Creekside, London SE8 3DZ",
    "invoice_number": "GR-3847",
    # Both day/month values are <= 12, so a deterministic reader cannot know the order.
    "invoice_date": "04/03/2026",
    "due_date": "02/04/2026",
    "purchase_order_number": None,
    "currency": "GBP",
    "items": [
        {"description": "Emergency pipe repair", "quantity": 1, "unit_price": 240.00, "tax": 48.00, "line_total": 240.00},
    ],
    "subtotal": 240.00,
    "tax_amount": 48.00,
    "additional_charges": 0.00,
    "discount": 0.00,
    "total_amount": 288.00,
}


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)

    _write_pdf(
        FIXTURES_DIR / "invoice_01_normal_digital.pdf",
        NORMAL_INVOICE,
        title="Invoice",
    )
    _write_image_fixture(
        FIXTURES_DIR / "invoice_02_scanned.png",
        SCANNED_INVOICE,
        dpi=190,
    )
    _write_pdf(
        FIXTURES_DIR / "invoice_03_missing_number.pdf",
        MISSING_NUMBER_INVOICE,
        title="Invoice",
        omit_invoice_number=True,
    )
    _write_pdf(
        FIXTURES_DIR / "invoice_04_incorrect_totals.pdf",
        INCORRECT_TOTALS_INVOICE,
        title="Invoice",
    )
    _write_pdf(
        FIXTURES_DIR / "invoice_05_duplicate.pdf",
        DUPLICATE_INVOICE,
        title="Invoice — duplicate copy",
    )
    _write_image_fixture(
        FIXTURES_DIR / "invoice_06_blurry_ambiguous.jpg",
        BLURRY_AMBIGUOUS_INVOICE,
        dpi=140,
        blur_radius=1.1,
        rotation=0.6,
        jpeg_quality=48,
    )

    expected = {
        "invoice_01_normal_digital.pdf": {
            "scenario": "Normal digital PDF",
            "expected": NORMAL_INVOICE,
            "validation_expectation": "All checks pass; extraction uses PDF text.",
        },
        "invoice_02_scanned.png": {
            "scenario": "Scanned invoice image",
            "expected": SCANNED_INVOICE,
            "validation_expectation": "OCR extracts values; calculations pass. OCR uncertainty may require review.",
        },
        "invoice_03_missing_number.pdf": {
            "scenario": "Missing invoice number",
            "expected": MISSING_NUMBER_INVOICE,
            "validation_expectation": "Required fields fail; duplicate check is skipped.",
        },
        "invoice_04_incorrect_totals.pdf": {
            "scenario": "Incorrect financial totals",
            "expected": INCORRECT_TOTALS_INVOICE,
            "validation_expectation": "Total calculation fails with a 150.00 difference.",
        },
        "invoice_05_duplicate.pdf": {
            "scenario": "Duplicate vendor and invoice number",
            "expected": DUPLICATE_INVOICE,
            "validation_expectation": "Potential duplicate flagged after invoice 01 is uploaded.",
        },
        "invoice_06_blurry_ambiguous.jpg": {
            "scenario": "Blurry invoice with ambiguous date",
            "expected": BLURRY_AMBIGUOUS_INVOICE,
            "validation_expectation": "Ambiguous date is withheld and flagged; low OCR confidence triggers review.",
        },
    }
    (FIXTURES_DIR / "expected_values.json").write_text(
        json.dumps(expected, indent=2), encoding="utf-8"
    )
    print(f"Wrote fixtures to {FIXTURES_DIR}")


def _write_pdf(
    path: Path,
    invoice: dict,
    *,
    title: str,
    omit_invoice_number: bool = False,
) -> None:
    document = pymupdf.open()
    page = document.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    margin = 52
    y = 64

    _text(page, margin, y, "SYNTHETIC TEST DOCUMENT", size=8, color=(0.55, 0.55, 0.55))
    y += 32
    _text(page, margin, y, invoice["vendor_name"], size=17, bold=True)
    y += 19
    _text(page, margin, y, invoice["vendor_address"], size=9, color=(0.3, 0.3, 0.3))
    y += 31
    page.draw_line((margin, y), (PAGE_WIDTH - margin, y), color=(0.78, 0.78, 0.76), width=0.8)
    y += 35
    _text(page, margin, y, title.upper(), size=24, bold=True)
    y += 31

    detail_rows = [
        ("Vendor", invoice["vendor_name"]),
        ("Vendor Address", invoice["vendor_address"]),
        ("Invoice Number", invoice["invoice_number"]),
        ("Invoice Date", invoice["invoice_date"]),
        ("Due Date", invoice["due_date"]),
        ("Purchase Order", invoice["purchase_order_number"]),
        ("Currency", invoice["currency"]),
    ]
    for label, value in detail_rows:
        if label == "Invoice Number" and omit_invoice_number:
            continue
        if value is None:
            continue
        _text(page, margin, y, f"{label}:", size=9, bold=True)
        _text(page, margin + 120, y, str(value), size=9)
        y += 17

    y += 16
    page.draw_line((margin, y), (PAGE_WIDTH - margin, y), color=(0.82, 0.82, 0.8), width=0.7)
    y += 18

    columns = {
        "description": margin,
        "quantity": 348,
        "unit_price": 408,
        "tax": 478,
        "line_total": 540,
    }
    _text(page, columns["description"], y, "Description", size=8, bold=True)
    _text(page, columns["quantity"], y, "Qty", size=8, bold=True)
    _text(page, columns["unit_price"], y, "Unit Price", size=8, bold=True)
    _text(page, columns["tax"], y, "Tax", size=8, bold=True)
    _text(page, columns["line_total"], y, "Line Total", size=8, bold=True)
    y += 13
    page.draw_line((margin, y), (PAGE_WIDTH - margin, y), color=(0.88, 0.88, 0.86), width=0.6)
    y += 19

    for item in invoice["items"]:
        _text(page, columns["description"], y, item["description"], size=9)
        _text(page, columns["quantity"], y, _number(item["quantity"], 0), size=9)
        _text(page, columns["unit_price"], y, _number(item["unit_price"]), size=9)
        _text(page, columns["tax"], y, _number(item["tax"]), size=9)
        _text(page, columns["line_total"], y, _number(item["line_total"]), size=9)
        y += 20

    y += 22
    totals = [
        ("Subtotal", invoice["subtotal"]),
        ("Tax Amount", invoice["tax_amount"]),
        ("Additional Charges", invoice["additional_charges"]),
        ("Discount", invoice["discount"]),
        ("Total Amount", invoice["total_amount"]),
    ]
    for index, (label, value) in enumerate(totals):
        is_total = label == "Total Amount"
        _text(page, 365, y, f"{label}:", size=10 if is_total else 9, bold=is_total)
        _text(page, 482, y, _number(value), size=10 if is_total else 9, bold=is_total)
        y += 21 if is_total else 17
        if is_total:
            page.draw_line((360, y - 10), (543, y - 10), color=(0.65, 0.65, 0.62), width=0.7)

    _text(
        page,
        margin,
        PAGE_HEIGHT - 46,
        "Synthetic invoice for the InvoiceCheck challenge. Not a real financial document.",
        size=7,
        color=(0.5, 0.5, 0.5),
    )

    document.set_metadata(
        {
            "title": "Synthetic test invoice",
            "author": "InvoiceCheck test fixtures",
            "subject": "Fictional invoice used for software testing",
        }
    )
    document.save(path)
    document.close()


def _write_image_fixture(
    path: Path,
    invoice: dict,
    *,
    dpi: int,
    blur_radius: float = 0.0,
    rotation: float = 0.0,
    jpeg_quality: int = 82,
) -> None:
    with tempfile.TemporaryDirectory(prefix="invoice-fixture-") as temp_dir:
        pdf_path = Path(temp_dir) / "source.pdf"
        _write_pdf(pdf_path, invoice, title="Invoice")
        document = pymupdf.open(pdf_path)
        page = document[0]
        zoom = dpi / 72
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        png_path = Path(temp_dir) / "page.png"
        pixmap.save(png_path)
        document.close()

        with Image.open(png_path) as source:
            image = source.convert("RGB")
            if rotation:
                image = image.rotate(rotation, expand=True, fillcolor="white")
            if blur_radius:
                image = image.filter(ImageFilter.GaussianBlur(radius=blur_radius))
            if path.suffix.lower() in {".jpg", ".jpeg"}:
                image.save(path, format="JPEG", quality=jpeg_quality, optimize=True)
            else:
                image.save(path, format="PNG")


def _text(page, x, y, value, *, size, bold=False, color=(0.08, 0.08, 0.08)):
    page.insert_text(
        (x, y),
        str(value),
        fontname="hebo" if bold else "helv",
        fontsize=size,
        color=color,
    )


def _number(value, decimals=2):
    if isinstance(value, (int, float)):
        return format_money(float(value)) if decimals else str(int(value))
    return str(value)


if __name__ == "__main__":
    main()
