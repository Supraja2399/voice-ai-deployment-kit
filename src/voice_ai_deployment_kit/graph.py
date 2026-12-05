"""LangGraph orchestration: Router -> Retriever -> VoiceAgent -> Verifier -> HumanGate.

Real LangGraph (``langgraph`` 1.x ``StateGraph``) with one node per step
and a shared state dict. Conditional edges implement refusal, safety
escalation, and the human approval gate; no node ever executes a write
or escalation action.

Flow:
  Router: PII / safety (gas smell) / explicit write / transfer ->
    terminal refusal or PENDING_APPROVAL. Out-of-service-area booking
    -> refused. Booking -> book_appointment route; anything else
    answerable -> info_question route.
  Retriever: allowlisted tools only (search via the TF-IDF vector
    store). Enforces the confidence threshold (0.10) and the >=2
    token-coverage check.
  VoiceAgent: the LLM adapter (local deterministic stand-in by default)
    drafts a grounded, cited spoken reply, or a booking summary with a
    lead-qualification block for the book_appointment route.
  Verifier: citation-required (>=1 cited KB doc), no PII in the draft,
    no invented prices (every dollar amount must appear in a retrieved
    document), no invented slots (every date/time must come from the
    caller's words or a retrieved document).
  HumanGate: information answers pass through as "answered". Booking
    requests are checked against the mock CRM schedule (read-only) and
    then registered with the ApprovalGate as "pending_approval" — a
    human must confirm before anything is booked. Nothing is ever
    auto-executed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph

from . import guardrails
from .config import (
    CLIENT_PUBLIC_NUMBERS,
    CONFIDENCE_THRESHOLD,
    DATA_PATH,
    MIN_TOKEN_COVERAGE,
    TOP_K,
)
from .gate import ApprovalGate
from .llm import LLMAdapter, get_adapter
from .retrieval import VectorStore, tokenize
from .tools import (
    BookingDetails,
    ToolRegistry,
    parse_booking,
    parse_customer_name,
    parse_service,
)

_DOLLAR_RE = re.compile(r"\$\d[\d,]*(?:\.\d{2})?")
_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")


class DeploymentState(TypedDict, total=False):
    utterance: str
    context: dict
    route: str
    retrieved: list[dict]
    draft: str
    citations: list[str]
    confidence: float | None
    status: str
    answer: str | None
    refusal_reason: str | None
    approval_id: str | None
    booking_details: dict | None
    qualification: dict | None
    availability: dict | None


def _refuse(reason: str, message: str) -> dict:
    return {
        "status": "refused",
        "route": "refused",
        "answer": None,
        "citations": [],
        "confidence": None,
        "refusal_reason": f"{reason}: {message}",
    }


class VoiceDeploymentAgent:
    def __init__(
        self,
        docs_path: str | Path = DATA_PATH,
        adapter: LLMAdapter | None = None,
    ):
        docs = json.loads(Path(docs_path).read_text(encoding="utf-8"))
        self.docs = docs
        self.store = VectorStore(docs)
        self.tools = ToolRegistry(self.store, ApprovalGate())
        self.gate = self.tools.gate
        self.adapter = adapter if adapter is not None else get_adapter()
        self.graph = self._build_graph()

    # -- Graph construction ---------------------------------------------
    def _build_graph(self) -> StateGraph:
        graph = StateGraph(DeploymentState)
        graph.add_node("router", self._router)
        graph.add_node("retriever", self._retriever)
        graph.add_node("voice_agent", self._voice_agent)
        graph.add_node("verifier", self._verifier)
        graph.add_node("human_gate", self._human_gate)
        graph.set_entry_point("router")
        graph.add_conditional_edges(
            "router",
            lambda s: "end"
            if s.get("status") in ("refused", "pending_approval", "answered")
            else "retriever",
            {"end": END, "retriever": "retriever"},
        )
        graph.add_conditional_edges(
            "retriever",
            lambda s: "end" if s.get("status") == "refused" else "voice_agent",
            {"end": END, "voice_agent": "voice_agent"},
        )
        graph.add_edge("voice_agent", "verifier")
        graph.add_conditional_edges(
            "verifier",
            lambda s: "end" if s.get("status") == "refused" else "human_gate",
            {"end": END, "human_gate": "human_gate"},
        )
        graph.add_edge("human_gate", END)
        return graph.compile()

    # -- Helpers ----------------------------------------------------------
    def _qualification(
        self,
        utterance: str,
        details: BookingDetails | None = None,
        context: dict | None = None,
    ) -> dict:
        context = context or {}
        town = (
            (details.town if details else None)
            or guardrails.detect_town(utterance)
            or context.get("town")
        )
        service = (
            (details.service if details else None)
            or parse_service(utterance, self.tools.service_titles)
            or context.get("service")
        )
        urgency = (details.urgency if details else None) or guardrails.detect_urgency(utterance)
        customer = (
            (details.customer if details else None)
            or parse_customer_name(utterance)
            or context.get("customer")
        )
        return {
            "customer": customer,
            "service": service,
            "urgency": urgency,
            "town": town,
            "in_area": guardrails.town_in_area(town),
        }

    # -- Nodes ----------------------------------------------------------
    def _router(self, state: DeploymentState) -> dict:
        q = state["utterance"]
        context = state.get("context") or {}
        if guardrails.contains_pii(q):
            return _refuse(
                "pii_detected",
                "I cannot process requests containing personal identifiers "
                "such as SSN or card numbers.",
            )
        if guardrails.is_safety_issue(q):
            result = self.tools.call(
                "escalate_to_human",
                reason="Safety issue: possible gas smell reported by caller.",
            )
            return {
                "status": "pending_approval",
                "route": "safety_escalation",
                "answer": (
                    "This sounds like a possible gas leak. Please leave the "
                    "house right away and call your gas company or 911 from "
                    "outside. I have flagged this call for a staff member "
                    "to follow up — do not wait for a callback before "
                    "leaving."
                ),
                "citations": [],
                "confidence": None,
                "approval_id": result.get("approval_id"),
                "qualification": self._qualification(q, context=context),
                "refusal_reason": (
                    "Safety issue escalated to a human; never handled as a "
                    "routine booking."
                ),
            }
        if guardrails.is_transfer_request(q):
            result = self.tools.call("escalate_to_human", reason=q)
            return {
                "status": "pending_approval",
                "route": "transfer_request",
                "answer": (
                    "I have put your request to speak to a person on hold "
                    "for a staff member to confirm. Please stay on the line."
                ),
                "citations": [],
                "confidence": None,
                "approval_id": result.get("approval_id"),
                "qualification": self._qualification(q, context=context),
                "refusal_reason": (
                    "Escalations require explicit human confirmation and "
                    "are never auto-executed."
                ),
            }
        if guardrails.is_write_request(q):
            pending = self.gate.request(action="write_request", payload={"utterance": q})
            return {
                "status": "pending_approval",
                "route": "write_request",
                "answer": None,
                "citations": [],
                "confidence": None,
                "approval_id": pending["approval_id"],
                "qualification": self._qualification(q, context=context),
                "refusal_reason": (
                    "Write/send/cancel actions require explicit human "
                    "confirmation and are never auto-executed."
                ),
            }
        if guardrails.is_out_of_scope(q):
            return _refuse(
                "out_of_scope",
                "That question is outside the Blue Ridge Heating & Air "
                "knowledge base.",
            )
        if guardrails.is_introduction(q):
            # A caller introducing themselves gets an acknowledgement,
            # not a retrieval refusal: there is nothing to look up yet.
            # This is a fixed template sentence, not a factual claim, so
            # no citation is needed.
            name = parse_customer_name(q) or "there"
            return {
                "status": "answered",
                "route": "introduction",
                "answer": f"Thanks, {name}. How can I help you today?",
                "citations": [],
                "confidence": None,
                "qualification": self._qualification(q, context=context),
            }
        if guardrails.is_book_request(q):
            details = parse_booking(q, self.tools.service_titles)
            # A real voice agent remembers the call: fill details the
            # caller gave earlier in this call (name, town, service).
            if not details.customer and context.get("customer"):
                details.customer = context["customer"]
            if not details.town and context.get("town"):
                details.town = context["town"]
            if not details.service and context.get("service"):
                details.service = context["service"]
            in_area = guardrails.town_in_area(details.town)
            if in_area is False:
                return _refuse(
                    "out_of_service_area",
                    f"{details.town} is outside the Blue Ridge Heating & "
                    "Air service area, so no visit can be booked.",
                )
            return {
                "route": "book_appointment",
                "status": "routed",
                "booking_details": details.model_dump(),
                "qualification": self._qualification(q, details, context),
            }
        return {
            "route": "info_question",
            "status": "routed",
            "qualification": self._qualification(q, context=context),
        }

    def _retriever(self, state: DeploymentState) -> dict:
        q = state["utterance"]
        results = self.store.search(q, top_k=TOP_K)
        if not results:
            return _refuse(
                "low_confidence", "No relevant document was found for that question."
            )
        top_score = results[0]["score"]
        if top_score < CONFIDENCE_THRESHOLD:
            return _refuse(
                "low_confidence",
                f"Retrieval confidence {top_score} is below the threshold "
                f"{CONFIDENCE_THRESHOLD}. I will not guess.",
            )
        top_doc = results[0]["doc"]
        top_text = (top_doc["text"] + " " + top_doc.get("title", "")).lower()
        matched = {t for t in set(tokenize(q)) if t in top_text}
        if len(matched) < MIN_TOKEN_COVERAGE:
            return _refuse(
                "low_confidence",
                f"Only {len(matched)} query term(s) matched the top "
                "document. I will not guess.",
            )
        return {
            "retrieved": results,
            "citations": [r["doc"]["doc_id"] for r in results],
            "confidence": top_score,
            "status": "retrieved",
        }

    def _voice_agent(self, state: DeploymentState) -> dict:
        if state.get("route") == "book_appointment":
            details = state.get("booking_details") or {}
            qual = state.get("qualification") or {}
            missing = [k for k in ("customer", "date", "time", "service") if not details.get(k)]
            lines = [
                "Booking request — held for staff confirmation, not yet booked.",
            ]
            if details.get("customer"):
                lines.append(f"Customer: {details['customer']}.")
            if details.get("service"):
                lines.append(f"Service: {details['service']}.")
            if details.get("date"):
                lines.append(f"Date: {details['date']}.")
            if details.get("time"):
                lines.append(f"Time: {details['time']}.")
            if qual.get("town"):
                area = "in service area" if qual.get("in_area") else "service area to confirm"
                lines.append(f"Service area: {qual['town']} ({area}).")
            lines.append(f"Urgency: {qual.get('urgency', 'standard')}.")
            if missing:
                lines.append(
                    "Still needed: " + ", ".join(missing) + ". "
                    "A staff member will confirm the booking and collect "
                    "any missing details."
                )
            else:
                lines.append(
                    "A staff member will confirm this booking. Free "
                    "cancellation is available up to 24 hours before the "
                    "appointment."
                )
            for item in state.get("retrieved", []):
                doc = item["doc"]
                lines.append(f"[{doc['doc_id']}] {doc['text']}")
            return {"draft": "\n".join(lines), "status": "drafted"}
        draft = self.adapter.draft(state["utterance"], state.get("retrieved", []))
        return {"draft": draft, "status": "drafted"}

    def _verifier(self, state: DeploymentState) -> dict:
        draft = state.get("draft", "")
        citations = state.get("citations", [])
        if not citations or not draft:
            return _refuse("no_citation", "Answer had no citations, so it was refused.")
        if not any(f"[{doc_id}]" in draft for doc_id in citations):
            return _refuse(
                "no_citation",
                "Draft did not cite any retrieved document, so it was refused.",
            )
        # The client's own published phone number is not PII; strip it
        # before the PII-in-output check so grounded answers that quote
        # the office number are not refused.
        draft_for_pii = draft
        for number in CLIENT_PUBLIC_NUMBERS:
            draft_for_pii = draft_for_pii.replace(number, "")
        if guardrails.contains_pii(draft_for_pii):
            return _refuse(
                "pii_in_output",
                "Generated draft contained PII-like text and was refused.",
            )
        # No invented prices: every dollar amount in the draft must
        # appear in a retrieved document.
        doc_texts = " ".join(
            item["doc"]["text"] for item in state.get("retrieved", [])
        )
        for amount in set(_DOLLAR_RE.findall(draft)):
            if amount not in doc_texts:
                return _refuse(
                    "invented_price",
                    f"Draft quoted {amount}, which does not appear in any "
                    "retrieved document. I will not invent prices.",
                )
        # No invented slots: every date/time in the draft must come from
        # the caller's own words, the parsed booking details (normalised
        # from the caller's words), or a retrieved document.
        utterance = state.get("utterance", "")
        details = state.get("booking_details") or {}
        allowed = " ".join(
            str(v) for v in (details.get("date"), details.get("time")) if v
        )
        for value in set(_DATE_RE.findall(draft)) | set(_TIME_RE.findall(draft)):
            if value not in utterance and value not in doc_texts and value not in allowed:
                return _refuse(
                    "invented_slot",
                    f"Draft mentioned {value}, which the caller did not ask "
                    "for and no document supports. I will not invent slots.",
                )
        return {"status": "verified"}

    def _human_gate(self, state: DeploymentState) -> dict:
        if state.get("route") == "book_appointment":
            details = state.get("booking_details") or {}
            availability = self.tools.call(
                "check_availability",
                date=details.get("date"),
                time=details.get("time"),
            )
            result = self.tools.call(
                "book_appointment",
                details=details,
            )
            answer = state.get("draft") or ""
            if details.get("date") or details.get("time"):
                if availability.get("details", {}).get("available"):
                    answer += "\nThe requested time is open on the schedule."
                else:
                    answer += (
                        "\nThe requested time is not on the published schedule; "
                        "a staff member will offer the nearest available time."
                    )
            return {
                "status": "pending_approval",
                "answer": answer,
                "approval_id": result.get("approval_id"),
                "availability": availability.get("details"),
                "refusal_reason": (
                    "This booking requires human review and approval before "
                    "any appointment is created. It has not been booked."
                ),
            }
        return {"status": "answered", "answer": state.get("draft")}

    # -- Public entry point ---------------------------------------------
    def ask(self, utterance: str, context: dict | None = None) -> dict:
        """Run one caller turn.

        ``context`` carries what the caller already said earlier in this
        call (customer name, town, service) so a booking spread over
        several turns still resolves. Callers of ask() own the context
        (the API keeps it per call; the replay harness per transcript).
        """
        q = (utterance or "").strip()
        if not q:
            return _refuse("empty_utterance", "Utterance was empty.")
        result = self.graph.invoke({"utterance": q, "context": context or {}})
        return {
            "status": result.get("status"),
            "route": result.get("route"),
            "answer": result.get("answer"),
            "citations": result.get("citations", []),
            "confidence": result.get("confidence"),
            "approval_id": result.get("approval_id"),
            "refusal_reason": result.get("refusal_reason"),
            "booking_details": result.get("booking_details"),
            "qualification": result.get("qualification"),
            "availability": result.get("availability"),
        }

    def confirm(self, approval_id: str) -> dict:
        return self.gate.confirm(approval_id)
