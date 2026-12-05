"""Allowlisted tools only — mock CRM integration.

The voice agent may call exactly four tools against the synthetic CRM.
Read-only lookups run immediately against synthetic data. Booking and
escalation are writes: they NEVER execute — they register a
PENDING_APPROVAL with the human gate and return that record. Any other
tool name is rejected.

All tool inputs and outputs are Pydantic v2 models, so the tool-calling
contract is typed end to end.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from . import guardrails
from .config import CRM_PATH
from .gate import ApprovalGate
from .retrieval import VectorStore

ALLOWED_TOOLS = {
    "lookup_customer",
    "check_availability",
    "book_appointment",
    "escalate_to_human",
}


class Customer(BaseModel):
    customer_id: str
    name: str
    town: str
    address: str
    phone: str
    notes: str = ""


class Job(BaseModel):
    job_id: str
    customer_id: str
    service: str
    date: str
    status: str
    technician: str


class Slot(BaseModel):
    slot_id: str
    date: str
    time: str
    technician: str
    status: str


class BookingDetails(BaseModel):
    customer: str | None = None
    service: str | None = None
    date: str | None = None
    time: str | None = None
    town: str | None = None
    urgency: str = "standard"


class ToolResult(BaseModel):
    status: str
    tool: str
    approval_id: str | None = None
    results: list = Field(default_factory=list)
    details: dict = Field(default_factory=dict)
    note: str = ""


_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

_DATE_RE = re.compile(
    r"\b(\d{4})-(\d{2})-(\d{2})\b"
    r"|\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\s+(\d{1,2})(?:st|nd|rd|th)?\b",
    re.I,
)
_TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", re.I)

# Most-specific service keywords first: "install" must win over the
# bare service word ("AC installation" must not parse as AC repair).
_SERVICE_KEYWORDS = [
    ("ac installation", "AC installation and replacement"),
    ("install a new ac", "AC installation and replacement"),
    ("install an ac", "AC installation and replacement"),
    ("new ac", "AC installation and replacement"),
    ("furnace installation", "Furnace installation"),
    ("install a new furnace", "Furnace installation"),
    ("new furnace", "Furnace installation"),
    ("furnace", "Furnace repair"),
    ("water heater", "Water heater repair"),
    ("drain", "Drain cleaning"),
    ("duct", "Duct cleaning"),
    ("tune-up", "Seasonal maintenance tune-up"),
    ("tune up", "Seasonal maintenance tune-up"),
    ("maintenance", "Seasonal maintenance tune-up"),
    ("air conditioning", "Emergency AC repair"),
    ("ac repair", "Emergency AC repair"),
    ("ac", "Emergency AC repair"),
    ("air conditioner", "Emergency AC repair"),
    ("heater", "Water heater repair"),
]


def parse_customer_name(text: str) -> str | None:
    """Extract a caller's name ("My name is ...", "This is ...", "for ...")."""
    m = guardrails.NAME_RE.search(text or "")
    return m.group(1) if m else None


def parse_service(utterance: str, service_titles: list[str]) -> str | None:
    """Deterministically map a caller utterance to a service title."""
    lowered = (utterance or "").lower()
    for title in service_titles:
        if title.lower() in lowered:
            return title
    for keyword, title in _SERVICE_KEYWORDS:
        if keyword in lowered:
            return title
    return None


def parse_booking(utterance: str, service_titles: list[str]) -> BookingDetails:
    """Deterministically extract booking details from a caller utterance.

    Dates are normalised to ISO (year 2026, the synthetic schedule year);
    times to 24-hour HH:MM. Town and urgency come from the guardrail
    detectors. No LLM is involved.
    """
    text = utterance or ""
    customer = parse_customer_name(text)

    date = None
    m = _DATE_RE.search(text)
    if m:
        if m.group(1):
            date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        else:
            month = _MONTHS[m.group(4).lower()]
            date = f"2026-{month:02d}-{int(m.group(5)):02d}"

    time = None
    m = _TIME_RE.search(text)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        if m.group(3).lower() == "pm" and hour != 12:
            hour += 12
        if m.group(3).lower() == "am" and hour == 12:
            hour = 0
        time = f"{hour:02d}:{minute:02d}"

    return BookingDetails(
        customer=customer,
        service=parse_service(text, service_titles),
        date=date,
        time=time,
        town=guardrails.detect_town(text),
        urgency=guardrails.detect_urgency(text),
    )


class ToolRegistry:
    def __init__(
        self,
        store: VectorStore,
        gate: ApprovalGate,
        crm_path: str | Path = CRM_PATH,
    ):
        self.store = store
        self.gate = gate
        crm = json.loads(Path(crm_path).read_text(encoding="utf-8"))
        self.customers = [Customer(**c) for c in crm["customers"]]
        self.jobs = [Job(**j) for j in crm["jobs"]]
        self.slots = [Slot(**s) for s in crm["slots"]]
        self.service_titles = [
            d["title"] for d in store.docs if d["type"] == "services"
        ]

    def call(self, tool_name: str, **kwargs) -> dict:
        if tool_name not in ALLOWED_TOOLS:
            return {
                "status": "rejected",
                "tool": tool_name,
                "error": f"Tool '{tool_name}' is not allowlisted.",
            }
        return getattr(self, f"_{tool_name}")(**kwargs).model_dump()

    def _lookup_customer(
        self, name: str | None = None, town: str | None = None, **_
    ) -> ToolResult:
        """Read-only lookup over the synthetic CRM customers."""
        results = []
        for customer in self.customers:
            if name and name.lower() not in customer.name.lower():
                continue
            if town and town.lower() != customer.town.lower():
                continue
            results.append(customer.model_dump())
        return ToolResult(status="ok", tool="lookup_customer", results=results)

    def _check_availability(
        self, date: str | None = None, time: str | None = None, **_
    ) -> ToolResult:
        """Read-only check of the synthetic appointment schedule."""
        results = []
        for slot in self.slots:
            if date and slot.date != date:
                continue
            if time and slot.time != time:
                continue
            results.append(slot.model_dump())
        available = [s for s in results if s["status"] == "available"]
        return ToolResult(
            status="ok",
            tool="check_availability",
            results=results,
            details={
                "requested": {"date": date, "time": time},
                "available": bool(available),
                "available_slots": available,
            },
        )

    def _book_appointment(self, details: dict | BookingDetails | None = None, **_) -> ToolResult:
        """NEVER books. Registers a human-approval request and returns it."""
        if isinstance(details, BookingDetails):
            payload = details.model_dump()
        else:
            payload = details or {}
        pending = self.gate.request(action="book_appointment", payload={"details": payload})
        return ToolResult(
            status="pending_approval",
            tool="book_appointment",
            approval_id=pending["approval_id"],
            details=payload,
            note=(
                "Booking was NOT made. A staff member must confirm this "
                "request before any appointment is created."
            ),
        )

    def _escalate_to_human(self, reason: str | None = None, **_) -> ToolResult:
        """NEVER escalates on its own. Registers a human-approval request."""
        pending = self.gate.request(
            action="escalate_to_human",
            payload={"reason": reason or "Caller asked for a human."},
        )
        return ToolResult(
            status="pending_approval",
            tool="escalate_to_human",
            approval_id=pending["approval_id"],
            note=(
                "The call was NOT escalated automatically. A staff member "
                "must confirm the escalation first."
            ),
        )
