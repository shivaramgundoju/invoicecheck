"""Shared test setup. Uses an isolated SQLite database and upload folder."""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="invoicecheck-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TEST_DATA_DIR / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_DATA_DIR / "uploads")
# Keep the API suite deterministic and offline even when a developer's local .env
# enables an LLM. Setting these to empty prevents load_dotenv from filling them in.
os.environ["LLM_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.invoice import DocumentBlob, Invoice, LineItem  # noqa: E402


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(client):
    with SessionLocal() as session:
        session.query(DocumentBlob).delete()
        session.query(LineItem).delete()
        session.query(Invoice).delete()
        session.commit()

    upload_dir = Path(os.environ["UPLOAD_DIR"])
    if upload_dir.exists():
        for file_path in upload_dir.iterdir():
            if file_path.is_file():
                file_path.unlink()
    yield


def _wait_for_processing(client, invoice_id: int, timeout: float = 120.0) -> dict:
    """Uploads are processed in the background, so poll until results are stored."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        payload = client.get(f"/api/invoices/{invoice_id}").json()
        if payload.get("extraction_mode") != "processing":
            return payload
        time.sleep(0.05)
    raise AssertionError(f"Invoice {invoice_id} was still processing after {timeout}s")


@pytest.fixture
def upload_fixture(client):
    def _upload(filename: str):
        path = FIXTURES_DIR / filename
        media_types = {
            ".pdf": "application/pdf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        response = client.post(
            "/api/invoices/upload",
            files={"file": (filename, path.read_bytes(), media_types[path.suffix.lower()])},
        )
        if response.status_code != 201:
            return response

        processed = _wait_for_processing(client, response.json()["id"])
        return SimpleNamespace(status_code=201, json=lambda: processed)

    return _upload
