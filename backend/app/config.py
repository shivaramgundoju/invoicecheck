"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _database_url_from_env() -> str:
    configured = os.getenv("DATABASE_URL")
    if not configured:
        return f"sqlite:///{(BACKEND_DIR / 'invoices.db').as_posix()}"
    prefix = "sqlite:///./"
    if configured.startswith(prefix):
        relative = configured[len(prefix) :]
        return f"sqlite:///{(BACKEND_DIR / relative).as_posix()}"
    # Hosts hand out URLs without a driver (postgres:// or postgresql://). SQLAlchemy
    # needs one spelled out, and psycopg 3 is the installed driver.
    for scheme in ("postgres://", "postgresql://"):
        if configured.startswith(scheme):
            return "postgresql+psycopg://" + configured[len(scheme) :]
    return configured


def _upload_dir_from_env() -> Path:
    configured = Path(os.getenv("UPLOAD_DIR", "uploads"))
    if not configured.is_absolute():
        configured = BACKEND_DIR / configured
    return configured


class Settings:
    app_name = "InvoiceCheck API"
    api_prefix = "/api"

    database_url: str = _database_url_from_env()
    upload_dir: Path = _upload_dir_from_env()
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024

    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    tesseract_cmd: str | None = os.getenv("TESSERACT_CMD") or None
    ocr_zoom: float = float(os.getenv("OCR_ZOOM", "2.0"))

    llm_api_key: str | None = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))

    allowed_extensions = {".pdf", ".jpg", ".jpeg", ".png"}

    @property
    def ai_is_configured(self) -> bool:
        return bool(self.llm_api_key)


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
