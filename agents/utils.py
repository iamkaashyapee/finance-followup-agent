from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class InvoiceRecord:
    invoice_no: str
    client_name: str
    amount: float
    due_date: date
    email: str
    followup_count: int

    @property
    def amount_currency(self) -> str:
        # Intentionally simple; avoids locale dependence.
        return f"${self.amount:,.2f}"


def parse_date_yyyy_mm_dd(value: str) -> date:
    # Security: strict parsing to avoid ambiguous dates.
    return datetime.strptime(value.strip(), "%Y-%m-%d").date()


def sanitize_text(value: str, *, max_len: int = 200) -> str:
    """
    Basic input sanitization:
    - Trim whitespace
    - Remove newlines/control chars (prevents prompt injection/format abuse)
    - Enforce max length
    """
    v = (value or "").strip()
    v = re.sub(r"[\r\n\t]+", " ", v)
    v = re.sub(r"\s{2,}", " ", v)
    return v[:max_len]


def sanitize_invoice_no(value: str) -> str:
    v = sanitize_text(value, max_len=40)
    # Keep common invoice characters only.
    v = re.sub(r"[^A-Za-z0-9\-_/#]", "", v)
    return v[:40]


def validate_email(value: str) -> Optional[str]:
    v = sanitize_text(value, max_len=254)
    if not v:
        return None
    return v if RE_EMAIL.match(v) else None


def safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default
