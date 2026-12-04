"""End-to-end API tests using the synthetic invoice fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.ocr_service import is_ocr_available


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["ai_configured"] is False
    assert "demo" in body["extraction_fallback"].lower()
    assert body["ocr_configured"] is True


def test_normal_pdf_extraction_and_validation(client, upload_fixture):
    response = upload_fixture("invoice_01_normal_digital.pdf")
    assert response.status_code == 201
    invoice = response.json()

    assert invoice["vendor_name"] == "Northstar Office Supplies Ltd"
    assert invoice["invoice_number"] == "NS-2026-1042"
    assert invoice["invoice_date"] == "2026-02-18"
    assert invoice["due_date"] == "2026-03-20"
    assert invoice["total_amount"] == "2784.00"
    assert len(invoice["line_items"]) == 2
    assert invoice["line_items"][0]["line_total"] == "1240.00"
    assert invoice["text_source"] == "pdf_text"
    assert invoice["extraction_mode"] == "demo_parser"
    assert invoice["overall_status"] == "ready_for_clerk_review"
    assert invoice["review_status"] == "pending_review"

    checks = {item["code"]: item for item in invoice["validation_results"]}
    assert checks["required_fields"]["status"] == "passed"
    assert checks["total_calculation"]["status"] == "passed"
    assert checks["duplicate"]["status"] == "passed"


def test_document_preview_endpoint(client, upload_fixture):
    invoice = upload_fixture("invoice_01_normal_digital.pdf").json()
    response = client.get(invoice["document_url"])
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["content-type"].startswith("application/pdf")


def test_edit_persists_and_review_resets_after_correction(client, upload_fixture):
    invoice = upload_fixture("invoice_01_normal_digital.pdf").json()
    invoice_id = invoice["id"]

    reviewed = client.post(f"/api/invoices/{invoice_id}/review")
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "reviewed"
    assert reviewed.json()["reviewed_at"] is not None

    payload = {
        **invoice,
        "vendor_name": "Northstar Office Supplies Limited",
        "invoice_number": "NS-2026-1042",
        "line_items": [
            {
                **item,
                "description": item["description"] + " (checked)",
            }
            for item in invoice["line_items"]
        ],
    }
    updated = client.put(f"/api/invoices/{invoice_id}", json=payload)
    assert updated.status_code == 200
    body = updated.json()
    assert body["vendor_name"] == "Northstar Office Supplies Limited"
    assert body["line_items"][0]["description"].endswith("(checked)")
    assert body["review_status"] == "pending_review"
    assert body["reviewed_at"] is None

    fetched = client.get(f"/api/invoices/{invoice_id}")
    assert fetched.status_code == 200
    assert fetched.json()["vendor_name"] == "Northstar Office Supplies Limited"


def test_editing_original_does_not_adopt_later_duplicate_warning(client, upload_fixture):
    original = upload_fixture("invoice_01_normal_digital.pdf").json()
    duplicate = upload_fixture("invoice_05_duplicate.pdf").json()
    assert duplicate["overall_status"] == "potential_duplicate"

    payload = {
        **original,
        "line_items": [
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "tax": item["tax"],
                "line_total": item["line_total"],
            }
            for item in original["line_items"]
        ],
    }
    updated = client.put(f"/api/invoices/{original['id']}", json=payload)
    assert updated.status_code == 200
    body = updated.json()
    assert body["duplicate_of_id"] is None
    assert body["overall_status"] == "ready_for_clerk_review"

    duplicate_payload = {
        **duplicate,
        "line_items": [
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "tax": item["tax"],
                "line_total": item["line_total"],
            }
            for item in duplicate["line_items"]
        ],
    }
    duplicate_updated = client.put(f"/api/invoices/{duplicate['id']}", json=duplicate_payload)
    assert duplicate_updated.status_code == 200
    assert duplicate_updated.json()["duplicate_of_id"] == original["id"]


def test_missing_invoice_number_requires_review(client, upload_fixture):
    invoice = upload_fixture("invoice_03_missing_number.pdf").json()
    assert invoice["invoice_number"] is None
    assert invoice["overall_status"] == "needs_human_review"

    checks = {item["code"]: item for item in invoice["validation_results"]}
    assert checks["required_fields"]["status"] == "failed"
    assert "invoice number" in checks["required_fields"]["message"].lower()
    assert checks["duplicate"]["status"] == "skipped"


def test_incorrect_total_is_reported(client, upload_fixture):
    invoice = upload_fixture("invoice_04_incorrect_totals.pdf").json()
    checks = {item["code"]: item for item in invoice["validation_results"]}
    assert checks["total_calculation"]["status"] == "failed"
    assert "1350.00" in checks["total_calculation"]["message"]
    assert "150.00" in checks["total_calculation"]["message"]
    assert invoice["overall_status"] == "needs_human_review"


def test_duplicate_vendor_and_invoice_number_detected(client, upload_fixture):
    original = upload_fixture("invoice_01_normal_digital.pdf").json()
    duplicate = upload_fixture("invoice_05_duplicate.pdf").json()

    assert duplicate["id"] != original["id"]
    assert duplicate["overall_status"] == "potential_duplicate"
    assert duplicate["duplicate_of_id"] == original["id"]
    checks = {item["code"]: item for item in duplicate["validation_results"]}
    assert checks["duplicate"]["status"] == "warning"
    assert "same vendor and invoice number" in checks["duplicate"]["message"].lower()


@pytest.mark.skipif(not is_ocr_available(), reason="Tesseract is not installed")
def test_scanned_image_uses_ocr(client, upload_fixture):
    invoice = upload_fixture("invoice_02_scanned.png").json()
    assert invoice["text_source"] == "ocr_image"
    assert invoice["ocr_confidence"] is not None
    assert invoice["vendor_name"] == "Bramble & Co Facilities"
    assert invoice["invoice_number"] == "BF-7719"
    assert invoice["total_amount"] == "543.60"
    assert len(invoice["line_items"]) == 2
    assert invoice["overall_status"] == "ready_for_clerk_review"


@pytest.mark.skipif(not is_ocr_available(), reason="Tesseract is not installed")
def test_blurry_ambiguous_date_is_withheld(client, upload_fixture):
    invoice = upload_fixture("invoice_06_blurry_ambiguous.jpg").json()
    assert invoice["invoice_date"] is None
    assert invoice["due_date"] is None
    assert invoice["overall_status"] == "needs_human_review"

    checks = {item["code"]: item for item in invoice["validation_results"]}
    assert checks["required_fields"]["status"] == "failed"
    assert checks["extraction_uncertainty"]["status"] == "warning"
    assert "ambiguous" in checks["extraction_uncertainty"]["message"].lower()


def test_list_invoices_returns_most_recent_first(client, upload_fixture):
    first = upload_fixture("invoice_01_normal_digital.pdf").json()
    second = upload_fixture("invoice_04_incorrect_totals.pdf").json()
    response = client.get("/api/invoices")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert ids[0] == second["id"]
    assert first["id"] in ids


def test_unsupported_and_fake_files_are_rejected(client):
    text_response = client.post(
        "/api/invoices/upload",
        files={"file": ("notes.txt", b"not an invoice", "text/plain")},
    )
    assert text_response.status_code == 415

    fake_pdf = client.post(
        "/api/invoices/upload",
        files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 400


def test_missing_invoice_returns_404(client):
    assert client.get("/api/invoices/999").status_code == 404
    assert client.post("/api/invoices/999/review").status_code == 404
