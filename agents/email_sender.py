from __future__ import annotations

import os
import smtplib
import socket
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional, Tuple

from dotenv import load_dotenv

from agents.utils import validate_email


SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587


def _parse_allowed_test_emails(raw: str) -> set[str]:
    """
    TEST_MODE safety:
    - Allows only a small whitelist to prevent accidental spam.
    - Stored as comma-separated emails in env var: ALLOWED_TEST_EMAILS
    """
    if not raw:
        return set()
    parts = [p.strip() for p in raw.split(",")]
    out: set[str] = set()
    for p in parts:
        v = validate_email(p)
        if v:
            out.add(v.lower())
    return out


def send_email_detailed(to_email: str, subject: str, body: str) -> Tuple[bool, Optional[str]]:
    """
    Sends a real email via Gmail SMTP (STARTTLS).

    Security handling:
    - Credentials are loaded ONLY from environment variables (.env via python-dotenv).
    - No credentials are printed or returned.
    - TEST_MODE (optional) restricts recipients to ALLOWED_TEST_EMAILS whitelist.

    Returns: (success, error_message)
    """
    load_dotenv()

    from_email = os.getenv("EMAIL_ADDRESS", "").strip()
    password = os.getenv("EMAIL_PASSWORD", "").strip()
    test_mode = os.getenv("TEST_MODE", "0").strip() == "1"
    allowed = _parse_allowed_test_emails(os.getenv("ALLOWED_TEST_EMAILS", "").strip())

    to_valid = validate_email(to_email or "")
    if not to_valid:
        return False, "Invalid recipient email address."

    from_valid = validate_email(from_email or "")
    if not from_valid or not password:
        return (
            False,
            "Missing EMAIL_ADDRESS or EMAIL_PASSWORD. Add them to your .env (use a Gmail App Password).",
        )

    if test_mode:
        if not allowed:
            return False, "TEST_MODE=1 is enabled but ALLOWED_TEST_EMAILS is empty."
        if to_valid.lower() not in allowed:
            return False, "Blocked by TEST_MODE whitelist (recipient not allowed)."

    # Build MIME message (plain text)
    msg = MIMEMultipart()
    msg["From"] = from_valid
    msg["To"] = to_valid
    msg["Subject"] = (subject or "").strip()[:180]
    msg.attach(MIMEText(body or "", "plain", "utf-8"))

    # Network safety: enforce a timeout so Streamlit doesn't hang indefinitely
    timeout_seconds = 20

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=timeout_seconds) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(from_valid, password)
            server.sendmail(from_valid, [to_valid], msg.as_string())
        return True, None
    except (smtplib.SMTPException, socket.timeout, OSError) as e:
        # Never include credentials. Only return safe error string.
        return False, f"SMTP error: {type(e).__name__}: {str(e)}"


def send_email(to_email: str, subject: str, body: str) -> bool:
    """
    Required simple signature.
    Returns True on success, False on failure.
    """
    ok, _err = send_email_detailed(to_email, subject, body)
    return ok

