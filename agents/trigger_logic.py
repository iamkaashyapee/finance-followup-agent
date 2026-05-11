from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

import pandas as pd

from agents.escalation_engine import EscalationDecision, decide_escalation, overdue_days
from agents.utils import (
    InvoiceRecord,
    parse_date_yyyy_mm_dd,
    safe_float,
    safe_int,
    sanitize_invoice_no,
    sanitize_text,
    validate_email,
)


@dataclass(frozen=True)
class TriggeredInvoice:
    invoice: InvoiceRecord
    overdue_days: int
    escalation: Optional[EscalationDecision]
    validation_errors: Tuple[str, ...]


REQUIRED_COLUMNS = [
    "invoice_no",
    "client_name",
    "amount",
    "due_date",
    "email",
    "followup_count",
]


def load_invoices_csv(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")
    return df


def _validate_row(row: pd.Series) -> Tuple[Optional[InvoiceRecord], Tuple[str, ...]]:
    """
    Security & reliability:
    - sanitize strings used in prompts/UI
    - strict due_date parsing
    - basic email format validation
    """
    errors: List[str] = []

    invoice_no_raw = str(row.get("invoice_no", ""))
    invoice_no = sanitize_invoice_no(invoice_no_raw)
    if not invoice_no:
        errors.append("Missing/invalid invoice_no")

    client_name = sanitize_text(str(row.get("client_name", "")), max_len=120)
    if not client_name:
        errors.append("Missing client_name")

    amount = safe_float(row.get("amount", 0.0), default=0.0)
    if amount <= 0:
        errors.append("Missing/invalid amount")

    due_date_raw = str(row.get("due_date", "")).strip()
    try:
        due_dt = parse_date_yyyy_mm_dd(due_date_raw)
    except Exception:
        due_dt = date.today()
        errors.append("Missing/invalid due_date (expected YYYY-MM-DD)")

    email_raw = str(row.get("email", ""))
    email = validate_email(email_raw)
    if not email:
        errors.append("Missing/invalid email")
        email = ""  # keep type stable

    followup_count = safe_int(row.get("followup_count", 0), default=0)
    if followup_count < 0:
        followup_count = 0
        errors.append("Invalid followup_count (must be >= 0)")

    if errors:
        return None, tuple(errors)

    inv = InvoiceRecord(
        invoice_no=invoice_no,
        client_name=client_name,
        amount=float(amount),
        due_date=due_dt,
        email=email,
        followup_count=int(followup_count),
    )
    return inv, tuple()


def detect_and_stage_overdue(
    df: pd.DataFrame, *, today: Optional[date] = None
) -> List[TriggeredInvoice]:
    today = today or date.today()
    triggered: List[TriggeredInvoice] = []

    for _, row in df.iterrows():
        inv, errs = _validate_row(row)
        if inv is None:
            # For dashboard visibility: keep invalid rows as non-triggered items.
            triggered.append(
                TriggeredInvoice(
                    invoice=InvoiceRecord(
                        invoice_no=sanitize_invoice_no(str(row.get("invoice_no", ""))),
                        client_name=sanitize_text(str(row.get("client_name", "")), max_len=120),
                        amount=safe_float(row.get("amount", 0.0), default=0.0),
                        due_date=today,
                        email=sanitize_text(str(row.get("email", "")), max_len=254),
                        followup_count=safe_int(row.get("followup_count", 0), default=0),
                    ),
                    overdue_days=0,
                    escalation=None,
                    validation_errors=errs,
                )
            )
            continue

        d = overdue_days(due_date=inv.due_date, today=today)
        esc = decide_escalation(overdue_days_count=d)
        triggered.append(
            TriggeredInvoice(
                invoice=inv,
                overdue_days=d,
                escalation=esc,
                validation_errors=tuple(),
            )
        )

    return triggered


def split_cases(
    triggered: List[TriggeredInvoice],
) -> Tuple[List[TriggeredInvoice], List[TriggeredInvoice], List[TriggeredInvoice]]:
    """
    Returns (overdue_email_cases, legal_cases, clean_non_overdue_or_invalid)
    """
    overdue_email: List[TriggeredInvoice] = []
    legal: List[TriggeredInvoice] = []
    other: List[TriggeredInvoice] = []

    for t in triggered:
        if t.validation_errors:
            other.append(t)
            continue
        if not t.escalation:
            other.append(t)
            continue
        if t.escalation.action == "legal":
            legal.append(t)
        else:
            overdue_email.append(t)

    return overdue_email, legal, other

