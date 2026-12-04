"""Small helpers shared by extraction, validation and duplicate detection."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation


MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def parse_date(value: str | None) -> tuple[date | None, str | None]:
    """Parse clear dates. Return a warning when a date is ambiguous or invalid."""
    if not value or not value.strip():
        return None, None

    raw = value.strip()
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned)

    iso_match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", cleaned)
    if iso_match:
        return _safe_date(
            int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)), raw
        )

    textual_day_first = re.fullmatch(
        r"(\d{1,2})[\s./-]+([A-Za-z]+)[\s,./-]+(\d{2,4})", cleaned
    )
    if textual_day_first:
        month = MONTHS.get(textual_day_first.group(2).lower())
        if month:
            year = _normalise_year(int(textual_day_first.group(3)))
            return _safe_date(year, month, int(textual_day_first.group(1)), raw)

    textual_month_first = re.fullmatch(
        r"([A-Za-z]+)[\s./-]+(\d{1,2})[\s,./-]+(\d{2,4})", cleaned
    )
    if textual_month_first:
        month = MONTHS.get(textual_month_first.group(1).lower())
        if month:
            year = _normalise_year(int(textual_month_first.group(3)))
            return _safe_date(year, month, int(textual_month_first.group(2)), raw)

    numeric = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", cleaned)
    if numeric:
        first = int(numeric.group(1))
        second = int(numeric.group(2))
        year = _normalise_year(int(numeric.group(3)))
        if first > 12 and second <= 12:
            return _safe_date(year, second, first, raw)
        if second > 12 and first <= 12:
            return _safe_date(year, first, second, raw)
        if first <= 12 and second <= 12:
            return None, (
                f"Date '{raw}' is ambiguous (day/month order cannot be established); "
                "confirm it against the original document."
            )

    return None, f"Date '{raw}' could not be interpreted confidently; confirm it manually."


def _normalise_year(year: int) -> int:
    if year < 100:
        return 2000 + year
    return year


def _safe_date(year: int, month: int, day: int, raw: str) -> tuple[date | None, str | None]:
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None, f"Date '{raw}' is not a valid calendar date; confirm it manually."
    if year < 2000 or year > 2100:
        return None, f"Date '{raw}' has an unusual year; confirm it manually."
    return parsed, None


def parse_decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if not isinstance(value, str):
        return None
    cleaned = value.strip().replace(",", "")
    for symbol in ("£", "$", "€", "¥"):
        cleaned = cleaned.replace(symbol, "")
    cleaned = cleaned.rstrip("%").strip()
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def format_money(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value:.2f}"


def format_quantity(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.normalize(), "f")


def normalise_vendor_name(value: str | None) -> str:
    if not value:
        return ""
    lowered = value.lower().replace("&", " and ")
    words = re.sub(r"[^a-z0-9\s]", " ", lowered).split()
    suffixes = {"ltd", "limited", "llc", "inc", "incorporated", "plc", "co", "company", "gmbh"}
    while words and words[-1] in suffixes:
        words.pop()
    return " ".join(words)


def normalise_invoice_number(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]", "", value.lower())


def clean_label(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" :|-")
