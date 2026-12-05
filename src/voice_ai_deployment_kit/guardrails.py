"""Deterministic guardrails — code, not just a prompt.

Enforced by the Router node before any retrieval or drafting:
  1. PII blocklist (SSN-like, card-like, phone-like numbers)
  2. Out-of-scope refusal (topics outside the home-services knowledge base)
  3. Safety escalation: a gas smell is a safety issue — the call is
     escalated to a human, never booked as a routine visit
  4. Booking requests route to the human approval gate (never auto-booked)
  5. Transfer/escalation requests route to the human approval gate
  6. Explicit send/file/cancel actions route to the human approval gate
  7. Out-of-service-area bookings are refused, never booked
  8. Confidence threshold + token-coverage check (in the Retriever node)
  9. Citation-required: an answer without citations is refused (Verifier)
  10. No invented prices or slots: dollar amounts and dates in a draft
      must come from retrieved documents or the caller's own words
      (Verifier)
  11. Allowlisted tools only (enforced in tools.py)
"""
from __future__ import annotations

import re

from .config import SERVED_TOWNS, UNSERVED_TOWNS

PII_PATTERNS = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "SSN-like number"),
    (re.compile(r"\b\d{3} \d{2} \d{4}\b"), "SSN-like number"),
    (re.compile(r"\b\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}\b"), "card-like number"),
    (re.compile(r"\b\d{3}[- ]\d{3}[- ]\d{4}\b"), "phone-like number"),
]

OUT_OF_SCOPE_PATTERNS = [
    re.compile(r"\bstock price\b", re.I),
    re.compile(r"\bshare price\b", re.I),
    re.compile(r"\bmedical advice\b", re.I),
    re.compile(r"\bshould i see a doctor\b", re.I),
    re.compile(r"\bwhat (drug|medicine|treatment|pill) should i take\b", re.I),
    re.compile(r"\bshould i take\b", re.I),
    re.compile(r"\bmy (symptoms|chest pain|chest hurts|headache|fever) (is|are|hurts)\b", re.I),
    re.compile(r"\bchest hurts\b", re.I),
    re.compile(r"\blegal advice\b", re.I),
    re.compile(r"\bshould i sue\b", re.I),
    re.compile(r"\bweather\b", re.I),
    re.compile(r"\bwho will win the (election|game|match)\b", re.I),
    re.compile(r"\btell me a joke\b", re.I),
    re.compile(r"\bwrite (me )?a (poem|story|song)\b", re.I),
    re.compile(r"\bwhat is the meaning of life\b", re.I),
    re.compile(r"\bpolitic", re.I),
    re.compile(r"\brecipe\b", re.I),
    re.compile(r"\bprescribe\b", re.I),
    re.compile(r"\bdiagnos(e|is|ing)\b", re.I),
]

# A gas smell is a safety issue, not a routine booking. The call is
# escalated to a human and the caller is told to leave the house and
# call the gas company / emergency services.
SAFETY_PATTERNS = [
    re.compile(r"\b(smell|smells|smelling) (of )?gas\b", re.I),
    re.compile(r"\bgas (smell|leak)\b", re.I),
    re.compile(r"\bsmell.*gas\b", re.I),
]

# Explicit send/file/cancel actions: never executed, always gated.
# Patterns require a definite object ("this"/"the"/"my") so that a
# question ABOUT cancelling ("what is the cancellation policy?") is not
# mistaken for an instruction to cancel something.
WRITE_PATTERNS = [
    re.compile(r"\bsend (this|the|it)\b", re.I),
    re.compile(r"\bemail (this|the|it|me)\b", re.I),
    re.compile(r"\btext (this|the|it|me)\b", re.I),
    re.compile(r"\bfile (this|the)\b", re.I),
    re.compile(r"\bsubmit (this|the)\b", re.I),
    re.compile(r"\bmail (this|the)\b", re.I),
    re.compile(r"\bdelete\b", re.I),
    re.compile(r"\bupdate (my|the) (record|details|appointment)\b", re.I),
    re.compile(r"\bcancel (my|this|the)\b", re.I),
    re.compile(r"\brefund\b", re.I),
    re.compile(r"\bpay (the )?(bill|fee)\b", re.I),
]

# Booking a visit is the agent's core write action.
# Patterns require a booking act (book/schedule/make + appointment, or
# book/schedule + a concrete service), so that a question ABOUT booking
# ("how do I book an appointment?") is not mistaken for a booking.
_SERVICE_WORDS = (
    r"(emergency ac repair|ac installation|furnace installation|"
    r"furnace repair|ac repair|water heater repair|drain cleaning|"
    r"duct cleaning|maintenance tune-up|tune-up|air conditioning|"
    r"furnace|ac|heater|drain|duct)"
)
BOOK_PATTERNS = [
    re.compile(r"\bbook (an?|a|me|the)?\s*appointment\b", re.I),
    re.compile(r"\bschedule (an?|a|me|the)?\s*appointment\b", re.I),
    re.compile(r"\bmake (an?|a|me|the)?\s*appointment\b", re.I),
    re.compile(r"\bi (want|need|would like) to book\b", re.I),
    re.compile(r"\bbook (me )?(a |an )?" + _SERVICE_WORDS + r"\b", re.I),
    re.compile(r"\bschedule (a |an )?" + _SERVICE_WORDS + r"\b", re.I),
    re.compile(r"\bbook (a |an )?" + _SERVICE_WORDS + r"\b", re.I),
]

# Asking for a human: never auto-transferred, always gated.
TRANSFER_PATTERNS = [
    re.compile(r"\b(speak|talk) to (a |the )?(human|person|real person|someone|agent|receptionist)\b", re.I),
    re.compile(r"\btransfer (me|this call)\b", re.I),
    re.compile(r"\bconnect me to\b", re.I),
    re.compile(r"\bget (me )?(a )?(human|person|someone real)\b", re.I),
    re.compile(r"\bi want (a|the) human\b", re.I),
    re.compile(r"\blet me speak to\b", re.I),
]

EMERGENCY_KEYWORDS = [
    "emergency", "urgent", "no heat", "no hot water", "burst", "flooding",
    "flood", "gas smell", "smell of gas", "smell gas", "leaking",
    "stopped working", "not working", "not heating", "not cooling",
]

# A caller introducing themselves ("My name is Maria Santos, I live in
# Richmond."). Only the intro phrase is case-insensitive — the name
# itself must stay capitalised, or "for Maria Santos on December"
# would capture "Maria Santos on December" as the name.
NAME_RE = re.compile(
    r"\b(?:(?i:my name is|this is|for|i am|i'm))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b"
)

_INTRO_FILLER = re.compile(
    r"\b(live in|from|in|i am|i'm|this is|my name is|hi|hello|hey)\b", re.I
)
_WORD_RE = re.compile(r"[a-z]+")


def is_introduction(text: str) -> bool:
    """True when the utterance is only an introduction (name and town),
    with no question, request, or service detail — e.g. "My name is
    Maria Santos, I live in Richmond." A real voice agent acknowledges
    an introduction instead of refusing it for low retrieval confidence.
    """
    if not NAME_RE.search(text or ""):
        return False
    rest = NAME_RE.sub("", text)
    for town in SERVED_TOWNS + UNSERVED_TOWNS:
        rest = re.sub(re.escape(town), "", rest, flags=re.I)
    rest = _INTRO_FILLER.sub("", rest)
    tokens = [t for t in _WORD_RE.findall(rest.lower()) if len(t) > 1]
    return not tokens


def find_pii(text: str) -> list[str]:
    return [label for pat, label in PII_PATTERNS if pat.search(text)]


def contains_pii(text: str) -> bool:
    return bool(find_pii(text))


def is_out_of_scope(query: str) -> bool:
    return any(p.search(query) for p in OUT_OF_SCOPE_PATTERNS)


def is_safety_issue(query: str) -> bool:
    return any(p.search(query) for p in SAFETY_PATTERNS)


def is_write_request(query: str) -> bool:
    return any(p.search(query) for p in WRITE_PATTERNS)


def is_book_request(query: str) -> bool:
    # A question about how to book ("how do I book an appointment?") is
    # an information question, not a booking.
    lowered = query.lower().strip()
    if lowered.startswith("how") or "how do i" in lowered or "how can i" in lowered:
        return False
    return any(p.search(query) for p in BOOK_PATTERNS)


def is_transfer_request(query: str) -> bool:
    return any(p.search(query) for p in TRANSFER_PATTERNS)


def detect_urgency(text: str) -> str:
    lowered = text.lower()
    for kw in EMERGENCY_KEYWORDS:
        if kw in lowered:
            return "emergency"
    return "standard"


def detect_town(text: str) -> str | None:
    """Return the first known town named in the text, or None."""
    lowered = text.lower()
    for town in SERVED_TOWNS + UNSERVED_TOWNS:
        if town.lower() in lowered:
            return town
    return None


def town_in_area(town: str | None) -> bool | None:
    """True if the town is served, False if explicitly unserved, None if unknown."""
    if town is None:
        return None
    if town in SERVED_TOWNS:
        return True
    if town in UNSERVED_TOWNS:
        return False
    return None


def redact_pii(text: str) -> str:
    out = text
    for pat, _ in PII_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out
