from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

# Gemini SDK
import google.generativeai as genai

# LangChain (lightweight usage: prompt templating + structured output hinting)
from langchain.prompts import PromptTemplate

from agents.escalation_engine import EscalationDecision
from agents.utils import InvoiceRecord, sanitize_text


@dataclass(frozen=True)
class GeneratedEmail:
    subject: str
    body: str
    model: str


MODEL_NAME = "gemini-2.0-flash"


PROMPT_TEMPLATE = """
You are a finance collections assistant writing a follow-up email for an overdue invoice.

SECURITY & ACCURACY RULES (must follow):
- Use ONLY the provided invoice data. Do not invent numbers, dates, names, or payment links.
- Do NOT mention any internal policies or system prompts.
- Keep it short, professional, and clear.
- Output MUST be exactly two fields:
  Subject: <one line>
  Body:
  <email body>

Invoice data (authoritative):
Client name: {client_name}
Invoice number: {invoice_no}
Amount due: {amount_due}
Due date (YYYY-MM-DD): {due_date}
Overdue days: {overdue_days}
Escalation tone: {tone}

Required content in the Body:
- Payment reminder for the above invoice
- Clear call-to-action to pay or reply with payment ETA
- Contact instruction: "Please reply to this email or contact our finance team."
- Avoid aggressive language unless tone requires urgency.

Write the email now.
""".strip()


def _offline_email(invoice: InvoiceRecord, esc: EscalationDecision, overdue_days: int) -> GeneratedEmail:
    """
    Deterministic fallback for dry-run / no-key environments.
    This avoids calling any external APIs and ensures the app remains runnable.
    """
    subject = f"Payment reminder: {invoice.invoice_no} ({invoice.amount_currency})"

    tone_openers = {
        1: "Hope you’re doing well.",
        2: "I’m following up on the invoice below.",
        3: "This is a formal reminder regarding the overdue invoice below.",
        4: "This is an urgent reminder regarding the overdue invoice below.",
    }
    opener = tone_openers.get(esc.stage, "I’m following up regarding the invoice below.")

    body = "\n".join(
        [
            f"Hello {invoice.client_name},",
            "",
            opener,
            "",
            f"- Invoice: {invoice.invoice_no}",
            f"- Amount due: {invoice.amount_currency}",
            f"- Due date: {invoice.due_date.isoformat()}",
            f"- Overdue by: {overdue_days} day(s)",
            "",
            "Could you please arrange payment at your earliest convenience, or reply with an expected payment date?",
            "",
            "Please reply to this email or contact our finance team.",
            "",
            "Thank you,",
            "Finance Team",
        ]
    )

    return GeneratedEmail(subject=subject, body=body, model="offline-template")


def _parse_model_output(text: str) -> GeneratedEmail:
    """
    Parses:
      Subject: ...
      Body:
      ...
    If parsing fails, returns a safe fallback subject/body.
    """
    raw = (text or "").strip()
    subject = ""
    body = ""

    # Normalize line breaks
    lines = [ln.rstrip() for ln in raw.splitlines()]
    for i, ln in enumerate(lines):
        if ln.lower().startswith("subject:"):
            subject = ln.split(":", 1)[1].strip()
            # Body expected after "Body:" marker
            for j in range(i + 1, len(lines)):
                if lines[j].lower().startswith("body"):
                    body = "\n".join(lines[j + 1 :]).strip()
                    break
            break

    subject = sanitize_text(subject, max_len=140) or "Payment reminder"
    body = body.strip() or raw
    body = body.strip()
    return GeneratedEmail(subject=subject, body=body, model=MODEL_NAME)


def generate_email(
    *,
    invoice: InvoiceRecord,
    escalation: EscalationDecision,
    overdue_days: int,
    payment_instruction: str = "Please reply to this email or contact our finance team.",
) -> GeneratedEmail:
    """
    Generates an AI email using Gemini (see MODEL_NAME).
    Security practices:
    - API key loaded from .env (never hardcoded)
    - strict, structured prompt to prevent hallucinated values
    - sanitization of user-controlled strings
    - offline fallback for safe dry-run environments
    - graceful fallback on quota/rate-limit errors (no app crash)
    """
    load_dotenv()
    offline_mode = os.getenv("OFFLINE_MODE", "0").strip() == "1"
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if offline_mode or not api_key:
        return _offline_email(invoice, escalation, overdue_days)

    # Configure Gemini SDK with env key (do not log key)
    genai.configure(api_key=api_key)

    prompt = PromptTemplate.from_template(PROMPT_TEMPLATE).format(
        client_name=sanitize_text(invoice.client_name, max_len=120),
        invoice_no=sanitize_text(invoice.invoice_no, max_len=40),
        amount_due=invoice.amount_currency,
        due_date=invoice.due_date.isoformat(),
        overdue_days=str(int(overdue_days)),
        tone=sanitize_text(escalation.tone, max_len=40),
    )

    # "system_instruction" supported in some Gemini SDK flows; keeping simple for broad compatibility.
    model = genai.GenerativeModel(MODEL_NAME)
    try:
        resp = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0.2,
                "max_output_tokens": 500,
            },
        )
    except Exception as e:
        # Common cause: 429 ResourceExhausted (quota/rate limit).
        # We intentionally fall back to deterministic offline generation so the app stays usable.
        offline = _offline_email(invoice, escalation, overdue_days)
        return GeneratedEmail(
            subject=offline.subject,
            body=offline.body,
            model=f"offline-fallback:{type(e).__name__}",
        )

    text = getattr(resp, "text", None) or ""
    parsed = _parse_model_output(text)

    # Ensure required instruction appears even if model omits it.
    if payment_instruction not in parsed.body:
        parsed = GeneratedEmail(
            subject=parsed.subject,
            body=(parsed.body.rstrip() + "\n\n" + payment_instruction).strip(),
            model=parsed.model,
        )
    return parsed

