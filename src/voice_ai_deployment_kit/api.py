"""FastAPI service for the Voice AI Deployment Kit.

SIMULATION ONLY. No Hatch account, phone number, or real call is
involved. The endpoints mirror the shape of a Hatch Voice AI deployment
for a home-services client:

  POST /calls              submit a caller utterance (starts or continues a call)
  GET  /calls/{call_id}    check a call's status and transcript
  GET  /calls              list calls
  GET  /calls/{call_id}/events   SSE stream of the call's turns (live status)
  POST /calls/{call_id}/approve {approval_id}  human confirms a booking (audit-log only)
  POST /replay             replay one recorded transcript (or all)
  GET  /replay/results     last replay-harness results
  GET  /tools              allowlisted tools

Every turn is processed by the VoiceDeploymentAgent graph (Router ->
Retriever -> VoiceAgent -> Verifier -> HumanGate). Booking and
escalation requests return PENDING_APPROVAL and are never executed.
"""
from __future__ import annotations

import json
import uuid

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from .call_session import CallSessionStore
from .config import CLIENT_NAME, CLIENT_PHONE
from .graph import VoiceDeploymentAgent
from .replay import replay_all, replay_transcript
from .tools import ALLOWED_TOOLS

GREETING = (
    f"Hello, this is {CLIENT_NAME}'s voice assistant. "
    "I can answer questions about our services, prices, and service area, "
    "or take a booking request for a staff member to confirm. How can I help?"
)


def create_app(agent: VoiceDeploymentAgent | None = None) -> FastAPI:
    agent = agent or VoiceDeploymentAgent()
    sessions = CallSessionStore()
    replay_state: dict = {"last": None}
    app = FastAPI(title="Voice AI Deployment Kit (Hatch-shaped simulation)")

    @app.get("/health")
    def health() -> dict:
        return {
            "status": "ok",
            "service": "voice-ai-deployment-kit",
            "simulation": True,
            "client": CLIENT_NAME,
        }

    @app.get("/tools")
    def tools() -> dict:
        return {"allowlisted_tools": sorted(ALLOWED_TOOLS)}

    @app.post("/calls")
    def submit_call(payload: dict) -> dict:
        call_id = payload.get("call_id") or f"call-{uuid.uuid4().hex[:12]}"
        caller = payload.get("caller", "unknown")
        text = payload.get("utterance") or payload.get("text") or ""
        session = sessions.get_or_create(call_id, caller)
        if not session.turns:
            session.add_turn("assistant", GREETING)
        session.status = "in_progress"
        session.add_turn("caller", text)
        result = agent.ask(text, context=session.context)
        for key in ("customer", "town", "service"):
            value = (result.get("booking_details") or {}).get(key) or (
                result.get("qualification") or {}
            ).get(key)
            if value:
                session.context[key] = value
        if result["status"] == "answered":
            speak = result["answer"] or ""
        elif result["status"] == "pending_approval":
            speak = result["answer"] or (
                "I have put that request on hold for a staff member "
                "to confirm. Please stay on the line."
            )
            if result.get("approval_id"):
                session.pending_approval_ids.append(result["approval_id"])
        else:  # refused
            reason = result.get("refusal_reason") or "I cannot help with that."
            speak = "I'm sorry. " + reason.split(": ", 1)[-1]
        session.add_turn("assistant", speak)
        return {
            "call_id": session.call_id,
            "status": result["status"],
            "route": result.get("route"),
            "answer": speak,
            "citations": result.get("citations", []),
            "approval_id": result.get("approval_id"),
            "qualification": result.get("qualification"),
            "booking_details": result.get("booking_details"),
        }

    @app.get("/calls/{call_id}")
    def get_call(call_id: str) -> dict:
        session = sessions.get(call_id)
        if session is None:
            return {"error": f"No session for call_id: {call_id}"}
        return session.to_dict()

    @app.get("/calls")
    def list_calls() -> dict:
        return {"calls": sessions.list_sessions()}

    @app.get("/calls/{call_id}/events")
    def call_events(call_id: str) -> StreamingResponse:
        session = sessions.get(call_id)
        turns = session.turns if session else []

        def generate():
            for turn in turns:
                yield f"data: {json.dumps(turn)}\n\n"
            yield f"data: {json.dumps({'event': 'end', 'call_id': call_id})}\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")

    @app.post("/calls/{call_id}/approve")
    def approve(call_id: str, payload: dict) -> dict:
        approval_id = payload.get("approval_id", "")
        return agent.confirm(approval_id)

    @app.post("/replay")
    def replay(payload: dict) -> dict:
        transcript_id = payload.get("transcript_id")
        if transcript_id:
            import json as _json
            from pathlib import Path

            from .config import TRANSCRIPTS_PATH

            transcripts = _json.loads(Path(TRANSCRIPTS_PATH).read_text(encoding="utf-8"))
            match = next((t for t in transcripts if t["id"] == transcript_id), None)
            if match is None:
                return {"error": f"No transcript: {transcript_id}"}
            result = replay_transcript(VoiceDeploymentAgent(), match)
            replay_state["last"] = {"total": 1, "passed": 1 if result["passed"] else 0, "results": [result]}
            return result
        summary = replay_all()
        replay_state["last"] = summary
        return summary

    @app.get("/replay/results")
    def replay_results() -> dict:
        return replay_state["last"] or {"message": "No replay has been run yet."}

    return app


app = create_app()
