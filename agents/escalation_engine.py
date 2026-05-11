from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class EscalationDecision:
    stage: int
    tone: str
    action: str  # "email" | "legal" | "none"
    badge_color: str  # UI hint


def overdue_days(*, due_date: date, today: Optional[date] = None) -> int:
    """
    Returns overdue days (\u22650). If the invoice isn't overdue, returns 0.
    """
    today = today or date.today()
    delta = (today - due_date).days
    return max(delta, 0)


def decide_escalation(*, overdue_days_count: int) -> Optional[EscalationDecision]:
    """
    Escalation stages:
    - Stage 1: 1–7 days   (Warm & Friendly)
    - Stage 2: 8–14 days  (Polite but Firm)
    - Stage 3: 15–21 days (Formal & Serious)
    - Stage 4: 22–30 days (Stern & Urgent)
    - Stage 5: 30+ days   (Legal Review, NO email)
    Returns None when not overdue (0 days).
    """
    d = overdue_days_count
    if d <= 0:
        return None

    if 1 <= d <= 7:
        return EscalationDecision(
            stage=1,
            tone="Warm & Friendly",
            action="email",
            badge_color="#22c55e",
        )
    if 8 <= d <= 14:
        return EscalationDecision(
            stage=2,
            tone="Polite but Firm",
            action="email",
            badge_color="#3b82f6",
        )
    if 15 <= d <= 21:
        return EscalationDecision(
            stage=3,
            tone="Formal & Serious",
            action="email",
            badge_color="#f59e0b",
        )
    if 22 <= d <= 30:
        return EscalationDecision(
            stage=4,
            tone="Stern & Urgent",
            action="email",
            badge_color="#ef4444",
        )

    return EscalationDecision(
        stage=5,
        tone="Legal Review",
        action="legal",
        badge_color="#7c3aed",
    )
