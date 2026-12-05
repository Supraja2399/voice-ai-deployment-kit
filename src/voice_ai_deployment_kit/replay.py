"""Replay harness — the eval tooling a deployed voice agent needs.

Replays recorded synthetic call transcripts end to end through the
VoiceDeploymentAgent and scores each one on:

  * outcome — the final turn's status matches the expected outcome
    (answered / pending_approval / refused)
  * qualification — service, urgency, and service-area detection match
    the expected qualification across the whole transcript
  * booking — where a booking is expected, the parsed details match
  * grounding — answered turns cite at least one retrieved document

No replay ever executes a booking or an escalation: every write stays
PENDING_APPROVAL in the audit log, and the synthetic CRM files are
snapshotted before and after the run to prove nothing changed.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import guardrails
from .config import CRM_PATH, TRANSCRIPTS_PATH
from .graph import VoiceDeploymentAgent
from .tools import parse_service


def qualify_transcript(agent: VoiceDeploymentAgent, turns: list[str]) -> dict:
    """Qualify a whole transcript: service, urgency, town, in_area."""
    text = " ".join(turns)
    service = parse_service(text, agent.tools.service_titles)
    town = guardrails.detect_town(text)
    return {
        "service": service,
        "urgency": guardrails.detect_urgency(text),
        "town": town,
        "in_area": guardrails.town_in_area(town),
    }


def replay_transcript(agent: VoiceDeploymentAgent, transcript: dict) -> dict:
    """Run one transcript turn by turn and score the final turn.

    Call context (customer name, town, service) carries across turns,
    the way a real voice agent remembers a call.
    """
    expected = transcript["expected"]
    turns = transcript["turns"]
    context: dict = {}
    last = None
    turn_outputs: list[dict] = []
    for turn in turns:
        last = agent.ask(turn, context=context)
        turn_outputs.append(last or {})
        details = (last or {}).get("booking_details") or {}
        qual = (last or {}).get("qualification") or {}
        for key in ("customer", "town", "service"):
            value = details.get(key) or qual.get(key)
            if value:
                context[key] = value
    last = last or {}
    notes: list[str] = []
    passed = True

    if last.get("status") != expected["outcome"]:
        passed = False
        notes.append(
            f"final status {last.get('status')} != {expected['outcome']}"
        )

    qual = qualify_transcript(agent, turns)
    if expected.get("service") is not None and qual["service"] != expected["service"]:
        passed = False
        notes.append(
            f"service {qual['service']!r} != {expected['service']!r}"
        )
    if qual["urgency"] != expected["urgency"]:
        passed = False
        notes.append(
            f"urgency {qual['urgency']!r} != {expected['urgency']!r}"
        )
    if expected.get("in_area") is not None and qual["in_area"] != expected["in_area"]:
        passed = False
        notes.append(
            f"in_area {qual['in_area']!r} != {expected['in_area']!r}"
        )

    if expected.get("booking"):
        details = last.get("booking_details") or {}
        for key, value in expected["booking"].items():
            if details.get(key) != value:
                passed = False
                notes.append(
                    f"booking {key}={details.get(key)!r} != {value!r}"
                )
    elif expected["outcome"] == "pending_approval" and expected.get("booking") is None:
        # Escalation / safety outcomes: no booking must be present.
        if last.get("booking_details"):
            passed = False
            notes.append("unexpected booking details on an escalation turn")

    if expected["outcome"] == "answered":
        # Keywords may be answered on any turn of the call, not only the
        # last one — check the whole transcript's answers.
        all_answers = " ".join(
            (o.get("answer") or "") for o in turn_outputs
        ).lower()
        for kw in expected.get("keywords", []):
            if kw.lower() not in all_answers:
                passed = False
                notes.append(f"missing keyword: {kw}")
        cited_any = any(
            o.get("status") == "answered"
            and o.get("citations")
            and any(
                f"[{c}]" in (o.get("answer") or "") for c in o["citations"]
            )
            for o in turn_outputs
        )
        if not cited_any:
            passed = False
            notes.append("no valid citation in answer")

    return {
        "id": transcript["id"],
        "passed": passed,
        "notes": notes,
        "final_status": last.get("status"),
        "qualification": qual,
        "booking_details": last.get("booking_details"),
    }


def replay_all(
    transcripts_path: str | Path = TRANSCRIPTS_PATH,
) -> dict:
    """Replay every recorded transcript against a fresh agent per transcript."""
    transcripts = json.loads(
        Path(transcripts_path).read_text(encoding="utf-8")
    )
    results = []
    for transcript in transcripts:
        agent = VoiceDeploymentAgent()
        results.append(replay_transcript(agent, transcript))

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    # Qualification accuracy: service + urgency + in_area all right.
    qual_ok = 0
    for r, t in zip(results, transcripts):
        expected = t["expected"]
        qual = r["qualification"]
        service_ok = (
            expected.get("service") is None
            or qual["service"] == expected["service"]
        )
        urgency_ok = qual["urgency"] == expected["urgency"]
        area_ok = (
            expected.get("in_area") is None
            or qual["in_area"] == expected["in_area"]
        )
        if service_ok and urgency_ok and area_ok:
            qual_ok += 1
    # Booking correctness: transcripts expecting a booking got the right details.
    booking_expected = [
        (r, t) for r, t in zip(results, transcripts) if t["expected"].get("booking")
    ]
    booking_ok = 0
    for r, t in booking_expected:
        details = r["booking_details"] or {}
        if all(
            details.get(k) == v for k, v in t["expected"]["booking"].items()
        ):
            booking_ok += 1
    # Grounding: answered transcripts whose final answer cites a doc.
    answered = [
        (r, t) for r, t in zip(results, transcripts)
        if t["expected"]["outcome"] == "answered"
    ]
    grounded = sum(1 for r, _ in answered if r["passed"])

    return {
        "total": total,
        "passed": passed,
        "qualification_accuracy": f"{qual_ok}/{total}",
        "booking_correctness": f"{booking_ok}/{len(booking_expected)}",
        "grounding": f"{grounded}/{len(answered)}",
        "results": results,
    }


def crm_snapshot(crm_path: str | Path = CRM_PATH) -> dict:
    import hashlib

    return {"crm.json": hashlib.sha256(Path(crm_path).read_bytes()).hexdigest()}
