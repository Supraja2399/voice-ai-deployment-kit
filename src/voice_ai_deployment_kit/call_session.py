"""Call session store: tracks the turns of one simulated call."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass
class CallSession:
    call_id: str
    caller: str
    status: str = "started"
    turns: list[dict] = field(default_factory=list)
    pending_approval_ids: list[str] = field(default_factory=list)
    # What the caller already said earlier in this call (customer name,
    # town, service) so bookings spread over several turns still resolve.
    context: dict = field(default_factory=dict)

    def add_turn(self, role: str, text: str) -> None:
        self.turns.append({"role": role, "text": text})

    def to_dict(self) -> dict:
        return {
            "call_id": self.call_id,
            "caller": self.caller,
            "status": self.status,
            "turns": self.turns,
            "pending_approval_ids": self.pending_approval_ids,
            "context": self.context,
        }


class CallSessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, CallSession] = {}

    def get_or_create(self, call_id: str | None, caller: str) -> CallSession:
        call_id = call_id or f"call-{uuid.uuid4().hex[:12]}"
        session = self._sessions.get(call_id)
        if session is None:
            session = CallSession(call_id=call_id, caller=caller)
            self._sessions[call_id] = session
        return session

    def get(self, call_id: str) -> CallSession | None:
        return self._sessions.get(call_id)

    def list_sessions(self) -> list[dict]:
        return [s.to_dict() for s in self._sessions.values()]
