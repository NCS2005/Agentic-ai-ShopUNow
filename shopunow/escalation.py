"""Human-escalation hand-off (stretch goal: Advanced Option 2 - interactive escalation form).

What this demo really does: it validates the contact form and creates a ticket object that lives
ONLY in the current Streamlit browser session. Nothing is emailed, messaged, phoned or written to
disk, and no human receives it. The confirmation says so explicitly.

Idempotency: every escalation gets one `escalation_id`. Submitting the form again for the same
escalation (double-click, browser rerun) returns the existing ticket instead of creating another.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timezone

from pydantic import BaseModel

from .policy import REASON_TEXT

DELIVERY_STATUS = "SIMULATED - stored in this browser session only; no email, SMS, call or real agent was contacted"

ESCALATION_HEADLINE = {
    "negative_sentiment": "I'm sorry this has been frustrating. I'm passing your message to a human support agent.",
    "unsupported_department": "That request is outside what this assistant can answer, so I'm passing it to a human agent.",
    "department_not_available_for_audience": "That topic is only available to signed-in ShopUNow employees, so I'm passing it to a human agent.",
}

_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,59}$")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def new_escalation_id() -> str:
    return uuid.uuid4().hex


def escalation_message(reasons: list[str]) -> str:
    head = ESCALATION_HEADLINE.get(reasons[0], "I'm passing your request to a human agent.")
    why = "; ".join(REASON_TEXT.get(r, r) for r in reasons)
    return f"{head} (Reason: {why}.) A human agent will call you back. Please share your contact details below."


class ContactDetails(BaseModel):
    name: str
    email: str
    phone: str
    preferred_contact: str


def validate_contact(name: str, email: str, phone: str, preferred_contact: str, consent: bool):
    """Return (ContactDetails | None, {field: error message})."""
    errors: dict[str, str] = {}
    name, email, phone = (name or "").strip(), (email or "").strip(), (phone or "").strip()
    if not name:
        errors["name"] = "Please enter your name."
    elif not _NAME_RE.match(name):
        errors["name"] = "Name should be 2-60 letters (spaces, dots, apostrophes and hyphens allowed)."
    if not email:
        errors["email"] = "Please enter your email address."
    elif not _EMAIL_RE.match(email):
        errors["email"] = "That email address doesn't look valid (example: name@example.com)."
    digits = re.sub(r"[\s\-()]", "", phone)
    if not phone:
        errors["phone"] = "Please enter a phone number."
    elif not re.fullmatch(r"\+?\d{10,13}", digits):
        errors["phone"] = "Phone number should contain 10-13 digits (an optional leading + is allowed)."
    if preferred_contact not in ("email", "phone"):
        errors["preferred_contact"] = "Choose email or phone."
    if not consent:
        errors["consent"] = "Please confirm that ShopUNow may contact you about this request."
    if errors:
        return None, errors
    return ContactDetails(name=name, email=email, phone=digits, preferred_contact=preferred_contact), {}


class Ticket(BaseModel):
    ticket_id: str
    escalation_id: str
    created_at_utc: str
    reasons: list[str]
    department: str | None
    query: str
    contact: ContactDetails
    delivery_status: str = DELIVERY_STATUS


class HandoffDesk:
    """Session-scoped simulated hand-off desk with idempotent submission."""

    def __init__(self):
        self._tickets: dict[str, Ticket] = {}
        self.submit_attempts = 0

    def submit(self, escalation_id: str, contact: ContactDetails, query: str, reasons: list[str], department: str | None):
        """Return (ticket, created). created=False means this escalation was already submitted."""
        self.submit_attempts += 1
        if escalation_id in self._tickets:
            return self._tickets[escalation_id], False
        tid = "SUN-" + hashlib.sha1(escalation_id.encode()).hexdigest()[:8].upper()
        t = Ticket(ticket_id=tid, escalation_id=escalation_id,
                   created_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   reasons=reasons, department=department, query=query, contact=contact)
        self._tickets[escalation_id] = t
        return t, True

    def tickets(self) -> list[Ticket]:
        return list(self._tickets.values())
