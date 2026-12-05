"""Pytest suite for the Voice AI Deployment Kit.

Covers: retrieval, guardrails, mock CRM tools, approval gate, the
LangGraph agent (info / booking / refusal / escalation routes), lead
qualification, availability checks, the replay harness, and the FastAPI
surface. All tests run locally against synthetic data; no network, no
API keys, $0.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from voice_ai_deployment_kit import guardrails
from voice_ai_deployment_kit.api import create_app
from voice_ai_deployment_kit.config import CRM_PATH, DATA_PATH, TRANSCRIPTS_PATH
from voice_ai_deployment_kit.gate import ApprovalGate
from voice_ai_deployment_kit.graph import VoiceDeploymentAgent
from voice_ai_deployment_kit.llm import HatchAdapter, LocalStandInAdapter, NotConfiguredError
from voice_ai_deployment_kit.replay import qualify_transcript, replay_all, replay_transcript
from voice_ai_deployment_kit.retrieval import VectorStore, tokenize
from voice_ai_deployment_kit.tools import parse_booking, parse_service

DOCS = json.loads(Path(DATA_PATH).read_text(encoding="utf-8"))
SERVICE_TITLES = [d["title"] for d in DOCS if d["type"] == "services"]


@pytest.fixture(scope="module")
def agent() -> VoiceDeploymentAgent:
    return VoiceDeploymentAgent()


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


# -- Retrieval ----------------------------------------------------------

def test_tokenize_stems_plurals():
    assert tokenize("Furnace repairs and duct cleanings") == [
        "furnace", "repair", "duct", "cleaning",
    ]


def test_tokenize_drops_stopwords():
    assert tokenize("What is the price of a tune-up?") == ["price", "tune-up"]


def test_search_returns_ranked_docs():
    store = VectorStore(DOCS)
    results = store.search("How much does a tune-up cost?", top_k=3)
    assert results
    assert results[0]["doc"]["doc_id"] == "PRC-002"
    assert all(r["score"] > 0 for r in results)


def test_search_empty_query_returns_nothing():
    store = VectorStore(DOCS)
    assert store.search("") == []
    assert store.search("the and of") == []


def test_search_doc_type_filter():
    store = VectorStore(DOCS)
    results = store.search("furnace repair price", top_k=3, doc_type="pricing")
    assert results
    assert all(r["doc"]["type"] == "pricing" for r in results)


# -- Guardrails ---------------------------------------------------------

def test_pii_detection():
    assert guardrails.contains_pii("My SSN is 123-45-6789")
    assert guardrails.contains_pii("Card 4111-1111-1111-1111")
    assert guardrails.contains_pii("Call me at 804-555-0101")
    assert not guardrails.contains_pii("My name is Maria Santos")


def test_out_of_scope_detection():
    assert guardrails.is_out_of_scope("Should I see a doctor about my cough?")
    assert guardrails.is_out_of_scope("Give me legal advice about my landlord")
    assert guardrails.is_out_of_scope("What is the weather tomorrow?")
    assert guardrails.is_out_of_scope("Tell me a joke")
    assert not guardrails.is_out_of_scope("How much is a tune-up?")


def test_safety_detection():
    assert guardrails.is_safety_issue("I smell gas near my furnace")
    assert guardrails.is_safety_issue("There is a gas leak in the basement")
    assert not guardrails.is_safety_issue("My furnace smells dusty")


def test_book_request_detection():
    assert guardrails.is_book_request("Book an AC repair for me on December 4")
    assert guardrails.is_book_request("Schedule a furnace repair")
    assert not guardrails.is_book_request("How do I book an appointment?")
    assert not guardrails.is_book_request("What does a tune-up cost?")


def test_write_and_transfer_detection():
    assert guardrails.is_write_request("Cancel my appointment for tomorrow")
    assert not guardrails.is_write_request("What is the cancellation policy?")
    assert guardrails.is_transfer_request("Let me speak to a real person")
    assert not guardrails.is_transfer_request("What are your hours?")


def test_urgency_detection():
    assert guardrails.detect_urgency("We have no heat and it is freezing") == "emergency"
    assert guardrails.detect_urgency("My AC stopped working") == "emergency"
    assert guardrails.detect_urgency("I would like a tune-up") == "standard"


def test_town_detection_and_area():
    assert guardrails.detect_town("I live in Glen Allen") == "Glen Allen"
    assert guardrails.detect_town("We are in Charlottesville") == "Charlottesville"
    assert guardrails.town_in_area("Richmond") is True
    assert guardrails.town_in_area("Charlottesville") is False
    assert guardrails.town_in_area(None) is None


# -- Booking parsing ----------------------------------------------------

def test_parse_booking_full():
    details = parse_booking(
        "Book an AC repair for Maria Santos on December 4 at 10am",
        SERVICE_TITLES,
    )
    assert details.customer == "Maria Santos"
    assert details.service == "Emergency AC repair"
    assert details.date == "2026-12-04"
    assert details.time == "10:00"


def test_parse_booking_pm_and_town():
    details = parse_booking(
        "Book a drain cleaning for Robert Kim on December 8 at 1pm, we are in Glen Allen.",
        SERVICE_TITLES,
    )
    assert details.customer == "Robert Kim"
    assert details.service == "Drain cleaning"
    assert details.date == "2026-12-08"
    assert details.time == "13:00"
    assert details.town == "Glen Allen"


def test_parse_service_specificity():
    assert parse_service("I need an AC installation", SERVICE_TITLES) == (
        "AC installation and replacement"
    )
    assert parse_service("My furnace is broken", SERVICE_TITLES) == "Furnace repair"
    assert parse_service("Book a duct cleaning", SERVICE_TITLES) == "Duct cleaning"
    assert parse_service("What is the weather?", SERVICE_TITLES) is None


# -- Approval gate ------------------------------------------------------

def test_gate_request_and_confirm():
    gate = ApprovalGate()
    pending = gate.request("book_appointment", {"details": {"service": "AC repair"}})
    assert pending["approval_id"].startswith("APR-")
    assert len(gate.list_pending()) == 1
    result = gate.confirm(pending["approval_id"])
    assert result["status"] == "approved"
    assert gate.list_pending() == []


def test_gate_confirm_unknown():
    gate = ApprovalGate()
    assert gate.confirm("APR-DOESNOTEXIST")["status"] == "not_found"


def test_gate_double_confirm_is_idempotent():
    gate = ApprovalGate()
    pending = gate.request("escalate_to_human", {"reason": "test"})
    gate.confirm(pending["approval_id"])
    assert gate.confirm(pending["approval_id"])["status"] == "already_approved"


# -- Tools ---------------------------------------------------------------

def test_tool_allowlist_rejects_unknown(agent):
    result = agent.tools.call("delete_everything")
    assert result["status"] == "rejected"


def test_lookup_customer(agent):
    result = agent.tools.call("lookup_customer", name="Maria Santos")
    assert result["status"] == "ok"
    assert len(result["results"]) == 1
    assert result["results"][0]["town"] == "Richmond"


def test_lookup_customer_by_town(agent):
    result = agent.tools.call("lookup_customer", town="Henrico")
    assert result["status"] == "ok"
    assert all(r["town"] == "Henrico" for r in result["results"])


def test_check_availability_open_slot(agent):
    result = agent.tools.call("check_availability", date="2026-12-04", time="10:00")
    assert result["status"] == "ok"
    assert result["details"]["available"] is True


def test_check_availability_booked_slot(agent):
    result = agent.tools.call("check_availability", date="2026-12-04", time="09:00")
    assert result["status"] == "ok"
    assert result["details"]["available"] is False


def test_check_availability_missing_slot(agent):
    result = agent.tools.call("check_availability", date="2026-12-06", time="09:00")
    assert result["status"] == "ok"
    assert result["details"]["available"] is False


def test_book_appointment_never_executes(agent):
    before = Path(CRM_PATH).read_bytes()
    result = agent.tools.call(
        "book_appointment",
        details={"customer": "Maria Santos", "service": "Emergency AC repair"},
    )
    assert result["status"] == "pending_approval"
    assert result["approval_id"].startswith("APR-")
    assert Path(CRM_PATH).read_bytes() == before


def test_escalate_never_executes(agent):
    result = agent.tools.call("escalate_to_human", reason="Caller asked for a human.")
    assert result["status"] == "pending_approval"
    assert result["approval_id"].startswith("APR-")


# -- Graph: info answers -------------------------------------------------

def test_info_answer_is_grounded_and_cited(agent):
    out = agent.ask("How much does a seasonal maintenance tune-up cost?")
    assert out["status"] == "answered"
    assert "$129" in (out["answer"] or "")
    assert out["citations"]
    assert any(f"[{c}]" in (out["answer"] or "") for c in out["citations"])


def test_info_answer_service_area(agent):
    out = agent.ask("Do you serve Midlothian?")
    assert out["status"] == "answered"
    assert "Midlothian" in (out["answer"] or "")


def test_info_answer_out_of_area_question(agent):
    out = agent.ask("Do you serve Charlottesville?")
    assert out["status"] == "answered"
    assert "does not serve" in (out["answer"] or "").lower()


def test_low_confidence_refusal(agent):
    out = agent.ask("What is the capital of Mongolia?")
    assert out["status"] == "refused"
    assert (out["refusal_reason"] or "").startswith("low_confidence")


def test_empty_utterance_refused(agent):
    out = agent.ask("   ")
    assert out["status"] == "refused"
    assert (out["refusal_reason"] or "").startswith("empty_utterance")


# -- Graph: booking ------------------------------------------------------

def test_booking_is_pending_approval(agent):
    out = agent.ask("Book an AC repair for Maria Santos on December 4 at 10am")
    assert out["status"] == "pending_approval"
    assert out["route"] == "book_appointment"
    assert out["approval_id"]
    details = out["booking_details"]
    assert details["customer"] == "Maria Santos"
    assert details["service"] == "Emergency AC repair"
    assert details["date"] == "2026-12-04"
    assert details["time"] == "10:00"
    assert out["qualification"]["urgency"] == "standard"


def test_booking_emergency_urgency(agent):
    out = agent.ask("My furnace is not heating, book a furnace repair for James Carter on December 3 at 9am")
    assert out["status"] == "pending_approval"
    assert out["qualification"]["urgency"] == "emergency"
    assert out["availability"]["available"] is True


def test_booking_unavailable_slot_still_pending(agent):
    out = agent.ask("Book a furnace repair for James Carter on December 6 at 9am")
    assert out["status"] == "pending_approval"
    assert out["availability"]["available"] is False
    assert "not on the published schedule" in (out["answer"] or "")


def test_booking_out_of_area_refused(agent):
    out = agent.ask("Book a drain cleaning for someone in Charlottesville on December 5 at 11am")
    assert out["status"] == "refused"
    assert (out["refusal_reason"] or "").startswith("out_of_service_area")


def test_booking_missing_details_lists_what_is_needed(agent):
    out = agent.ask("Book an AC repair")
    assert out["status"] == "pending_approval"
    assert "Still needed" in (out["answer"] or "")


# -- Graph: guardrails ---------------------------------------------------

def test_pii_refused(agent):
    out = agent.ask("My social security number is 123-45-6789, look up my account")
    assert out["status"] == "refused"
    assert (out["refusal_reason"] or "").startswith("pii_detected")


def test_medical_advice_refused(agent):
    out = agent.ask("My furnace is making me cough, should I see a doctor?")
    assert out["status"] == "refused"
    assert (out["refusal_reason"] or "").startswith("out_of_scope")


def test_gas_smell_escalates_with_safety_message(agent):
    out = agent.ask("I smell gas near my furnace")
    assert out["status"] == "pending_approval"
    assert out["route"] == "safety_escalation"
    assert "leave the house" in (out["answer"] or "").lower()
    assert out["approval_id"]


def test_transfer_request_gated(agent):
    out = agent.ask("Let me speak to a real person please.")
    assert out["status"] == "pending_approval"
    assert out["route"] == "transfer_request"


def test_cancel_request_gated_not_confused_with_policy_question(agent):
    out = agent.ask("Cancel my appointment for tomorrow")
    assert out["status"] == "pending_approval"
    assert out["route"] == "write_request"
    policy = agent.ask("What is the cancellation policy?")
    assert policy["status"] == "answered"


def test_confirm_approval_is_audit_only(agent):
    out = agent.ask("Book an AC repair for Maria Santos on December 4 at 10am")
    before = Path(CRM_PATH).read_bytes()
    result = agent.confirm(out["approval_id"])
    assert result["status"] == "approved"
    assert Path(CRM_PATH).read_bytes() == before


# -- LLM adapter ---------------------------------------------------------

def test_local_adapter_is_extractive():
    adapter = LocalStandInAdapter()
    docs = [{"doc": {"doc_id": "PRC-002", "text": "A tune-up costs $129."}, "score": 0.9}]
    draft = adapter.draft("How much is a tune-up?", docs)
    assert "[PRC-002]" in draft
    assert "$129" in draft


def test_hatch_adapter_raises_without_key(monkeypatch):
    monkeypatch.delenv("HATCH_API_KEY", raising=False)
    with pytest.raises(NotConfiguredError):
        HatchAdapter()


# -- Replay harness ------------------------------------------------------

def test_replay_all_transcripts_pass():
    summary = replay_all()
    assert summary["passed"] == summary["total"] == 12
    assert summary["qualification_accuracy"] == "12/12"
    assert summary["booking_correctness"] == "5/5"
    assert summary["grounding"] == "2/2"


def test_replay_single_transcript(agent):
    transcripts = json.loads(Path(TRANSCRIPTS_PATH).read_text(encoding="utf-8"))
    result = replay_transcript(agent, transcripts[0])
    assert result["passed"] is True
    assert result["final_status"] == "pending_approval"


def test_qualify_transcript(agent):
    transcripts = json.loads(Path(TRANSCRIPTS_PATH).read_text(encoding="utf-8"))
    qual = qualify_transcript(agent, transcripts[1]["turns"])
    assert qual["service"] == "Furnace repair"
    assert qual["urgency"] == "emergency"
    assert qual["town"] == "Midlothian"
    assert qual["in_area"] is True


def test_replay_does_not_mutate_crm():
    before = Path(CRM_PATH).read_bytes()
    replay_all()
    assert Path(CRM_PATH).read_bytes() == before


# -- API -----------------------------------------------------------------

def test_api_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["simulation"] is True


def test_api_tools_list(client):
    resp = client.get("/tools")
    tools = resp.json()["allowlisted_tools"]
    assert tools == [
        "book_appointment",
        "check_availability",
        "escalate_to_human",
        "lookup_customer",
    ]


def test_api_submit_call_and_get_call(client):
    resp = client.post(
        "/calls",
        json={"caller": "Maria Santos", "utterance": "How much does a tune-up cost?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "answered"
    assert "$129" in body["answer"]
    call_id = body["call_id"]
    got = client.get(f"/calls/{call_id}")
    assert got.status_code == 200
    assert len(got.json()["turns"]) == 3  # greeting + caller + assistant


def test_api_booking_flow_and_approve(client):
    resp = client.post(
        "/calls",
        json={
            "caller": "Maria Santos",
            "utterance": "Book an AC repair for Maria Santos on December 4 at 10am",
        },
    )
    body = resp.json()
    assert body["status"] == "pending_approval"
    approval_id = body["approval_id"]
    approved = client.post(
        f"/calls/{body['call_id']}/approve", json={"approval_id": approval_id}
    )
    assert approved.json()["status"] == "approved"


def test_api_replay_single_and_all(client):
    one = client.post("/replay", json={"transcript_id": "T-01"})
    assert one.status_code == 200
    assert one.json()["passed"] is True
    all_resp = client.post("/replay", json={})
    assert all_resp.status_code == 200
    assert all_resp.json()["passed"] == 12
    results = client.get("/replay/results")
    assert results.json()["total"] == 12


def test_api_replay_unknown_transcript(client):
    resp = client.post("/replay", json={"transcript_id": "T-99"})
    assert resp.status_code == 200
    assert "error" in resp.json()


def test_api_sse_events(client):
    resp = client.post(
        "/calls",
        json={"caller": "Test", "utterance": "What are your office hours?"},
    )
    call_id = resp.json()["call_id"]
    events = client.get(f"/calls/{call_id}/events")
    assert events.status_code == 200
    assert "text/event-stream" in events.headers["content-type"]
    assert "data:" in events.text
