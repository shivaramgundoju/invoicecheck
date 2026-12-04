"""Focused tests for parsing, AI response handling and validation helpers."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import httpx

from app.config import settings
from app.services import ai_extractor
from app.services.text_utils import (
    normalise_invoice_number,
    normalise_vendor_name,
    parse_date,
)
from app.services.validation_service import validate_invoice


def test_ambiguous_date_is_not_guessed():
    parsed, warning = parse_date("04/03/2026")
    assert parsed is None
    assert warning is not None
    assert "ambiguous" in warning.lower()


def test_clear_dates_are_parsed():
    assert parse_date("18 February 2026")[0] == date(2026, 2, 18)
    assert parse_date("2026-02-18")[0] == date(2026, 2, 18)
    assert parse_date("18/02/2026")[0] == date(2026, 2, 18)


def test_duplicate_normalisation_ignores_case_suffixes_and_punctuation():
    assert normalise_vendor_name("Northstar Office Supplies Ltd.") == normalise_vendor_name(
        "NORTHSTAR OFFICE SUPPLIES LIMITED"
    )
    assert normalise_invoice_number("NS-2026-1042") == normalise_invoice_number("ns 2026 1042")


class _FakeResponse:
    status_code = 200

    def __init__(self, content: str):
        self._content = content

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


class _FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def post(self, endpoint, headers=None, json=None):
        import json as json_lib

        payload = {
            "vendor_name": "Example Supplier Ltd",
            "invoice_number": "EX-001",
            "invoice_date": "2026-01-15",
            "due_date": "2026-02-15",
            "currency": "GBP",
            "subtotal": 100,
            "tax_amount": 20,
            "total_amount": 120,
            "line_items": [
                {
                    "description": "Example item",
                    "quantity": 2,
                    "unit_price": 50,
                    "tax": 20,
                    "line_total": 100,
                }
            ],
        }
        return _FakeResponse(json_lib.dumps(payload))


def test_configured_ai_path_validates_structured_response(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(ai_extractor.httpx, "Client", _FakeClient)

    outcome = ai_extractor.extract_invoice_fields("Example Supplier Ltd invoice text")

    assert outcome.mode == "ai"
    assert outcome.fields.vendor_name == "Example Supplier Ltd"
    assert outcome.fields.invoice_date == "2026-01-15"
    assert outcome.fields.total_amount == 120
    assert outcome.fields.line_items[0].quantity == 2


def test_ai_http_failure_uses_labelled_local_fallback(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")

    class _FailingClient(_FakeClient):
        def post(self, endpoint, headers=None, json=None):
            raise httpx.ConnectError("provider unavailable")

    monkeypatch.setattr(ai_extractor.httpx, "Client", _FailingClient)
    outcome = ai_extractor.extract_invoice_fields(
        "Vendor: Example Supplier Ltd\nInvoice Number: EX-001\nTotal Amount: 120.00"
    )
    assert outcome.mode == "local_fallback"
    assert outcome.warnings
    assert "fallback" in outcome.warnings[0].lower()
    assert outcome.fields.vendor_name == "Example Supplier Ltd"


def test_validation_distinguishes_unperformed_checks_from_passes():
    invoice = SimpleNamespace(
        vendor_name="Example Supplier Ltd",
        invoice_number="EX-001",
        invoice_date=date(2026, 1, 15),
        due_date=None,
        currency=None,
        subtotal=None,
        tax_amount=None,
        additional_charges=None,
        discount=None,
        total_amount=None,
        line_items=[],
    )
    checks, overall = validate_invoice(
        invoice, duplicate=None, extraction_warnings=[]
    )
    by_code = {check.code: check for check in checks}
    assert by_code["required_fields"].status == "failed"
    assert by_code["currency"].status == "warning"
    assert by_code["subtotal"].status == "skipped"
    assert by_code["due_date"].status == "skipped"
    assert overall == "needs_human_review"
