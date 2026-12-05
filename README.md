# Voice AI Deployment Kit — Hatch Forward Deployed Engineer (Voice AI) Simulation

Proof project for the **Hatch — Forward Deployed Engineer (Voice AI)**
application, verified live Dec 1, 2026 on Hatch's Ashby board:
https://jobs.ashbyhq.com/hatch/ed801333-2dc9-4bba-9bff-0ec38a2b05b1

> **SIMULATION — read this first.** This repo shows how a voice agent
> would be deployed for a home-services client, using synthetic data.
> There is no Hatch account, no phone system, and no real call here.
> Nothing in this repo is a Hatch deployment, and nothing in it claims
> Hatch production experience. The fictional client (Blue Ridge Heating
> & Air, Richmond, VA), callers, customers, jobs, and appointment slots
> are all synthetic.

## What it is

**Concept — Voice AI Deployment Kit.** A FastAPI service that deploys
a voice agent for a fictional HVAC/plumbing business and evaluates it
with a replay harness — the two halves of the Hatch FDE role: deploy
the agent for a client, then build the tooling that proves it works.

Behind the API sits a **real LangGraph StateGraph** assistant:

```
Router -> Retriever -> VoiceAgent -> Verifier -> HumanGate
```

- **Router** — PII blocklist, safety escalation (a gas smell is never
  booked as a routine visit), out-of-scope refusal, transfer and write
  requests routed to the human gate; out-of-service-area bookings
  refused; booking requests routed to the booking flow; introductions
  ("My name is Maria Santos, I live in Richmond.") acknowledged
  instead of refused for low retrieval confidence.
- **Retriever** — offline TF-IDF vector-search stand-in over a
  synthetic 40-document knowledge base (services, pricing, service
  areas, policies, hours, FAQs).
- **VoiceAgent** — deterministic local LLM stand-in (no API keys, $0)
  drafting grounded, cited spoken replies, or a booking summary with a
  lead-qualification block (service, urgency, service area).
- **Verifier** — citation-required; refuses any answer without a cited
  retrieved document, any draft containing PII, any invented price
  (every dollar amount must appear in a retrieved document), and any
  invented slot (every date/time must come from the caller's words,
  the parsed booking details, or a retrieved document).
- **HumanGate** — information answers pass through as "answered".
  Every booking is first checked against the mock CRM schedule
  (read-only) and then registered with the ApprovalGate as
  `PENDING_APPROVAL` — a human must confirm before anything is booked.
  Nothing is ever auto-executed.

The agent remembers the call: customer name, town, and service given
in an earlier turn carry into a booking made in a later turn.

**Mock CRM integration** (`tools.py`) — allowlisted tools only:
`lookup_customer` (read-only), `check_availability` (read-only),
`book_appointment` (gated), `escalate_to_human` (gated). All tool
inputs and outputs are Pydantic v2 models. Any other tool name is
rejected.

**Replay harness** (`replay.py`) — the eval tooling the role builds.
12 recorded synthetic call transcripts are replayed end to end through
the agent and scored on outcome, lead qualification (service, urgency,
service area), booking correctness, and grounding. No replay ever
executes a booking or an escalation; the synthetic CRM file is
snapshotted before and after to prove nothing changed.

## Verified numbers (re-run from a clean shell, Dec 1, 2026)

- **pytest: 55/55 passed**
- **Frozen eval: 36/36 passed** — 12/12 factual, 12/12 grounding,
  12/12 guardrail
- **Citation coverage: 22/22 (100%)** on answered turns
- **False automatic actions: 0** — no booking or escalation was ever
  executed; the synthetic CRM file is byte-identical before and after
  the eval
- **Replay harness: 12/12 transcripts passed** — qualification
  accuracy 12/12, booking correctness 5/5, grounding 2/2
- **Deploy gate: PASS** (pytest + frozen eval + replay + data
  unchanged + 0 false automatic actions)
- **Cost: $0** — local run, no API keys, no network calls

## How to run

```bash
python -m venv .venv-hatch
source .venv-hatch/bin/activate
pip install -r requirements.txt

# Tests
PYTHONPATH=src:. python -m pytest tests/ -q

# Frozen eval (36 cases) + replay harness (12 transcripts)
PYTHONPATH=src:. python eval/run_eval.py
PYTHONPATH=src:. python eval/run_replay.py

# CI-style deploy gate
PYTHONPATH=src:. python scripts/deploy_gate.py

# API server (simulation)
PYTHONPATH=src:. uvicorn voice_ai_deployment_kit.api:app --port 8000
# GET  /health
# GET  /tools
# POST /calls            {"caller": "...", "utterance": "..."}
# GET  /calls/{call_id}
# GET  /calls/{call_id}/events   (SSE live status)
# POST /calls/{call_id}/approve  {"approval_id": "APR-..."}
# POST /replay           {"transcript_id": "T-01"} or {} for all
# GET  /replay/results
```

Example call turn:

```bash
curl -X POST localhost:8000/calls -H 'Content-Type: application/json' \
  -d '{"caller": "Maria Santos", "utterance": "How much does a tune-up cost?"}'
# -> {"status": "answered", "answer": "Based on the Blue Ridge Heating & Air
#      documents:\n[PRC-002] A seasonal maintenance tune-up costs $129 ...",
#      "citations": ["PRC-002", "SVC-005", "FAQ-006"], ...}
```

## What is simulated vs real

| Piece | Status |
|---|---|
| Hatch Voice AI / phone system | None — no Hatch account, no phone number, no real call |
| Voice agent (LangGraph StateGraph) | Real, runs locally |
| Knowledge Engine / vector search | Offline TF-IDF stand-in for a managed vector DB |
| LLM | Local deterministic stand-in; `HatchAdapter` in `llm.py` is code shape only and raises unless `HATCH_API_KEY` is set — never invoked by tests, eval, or replay |
| CRM (customers, jobs, slots) | Synthetic JSON; read-only tools only |
| Booking / escalation execution | Never executed; approval gate is audit-log only |
| Call transcripts | Synthetic, hand-written |
| Elixir / Go | Not used and not claimed — this kit is Python, the named Hatch stack language Lakshmi works in |

## Repo layout

```
src/voice_ai_deployment_kit/   FastAPI app, LangGraph graph, tools, guardrails, gate, replay
data/synthetic/                40 KB docs + mock CRM (8 customers, 6 jobs, 14 slots) + 12 transcripts
scripts/generate_data.py       Regenerates the synthetic data
scripts/deploy_gate.py         CI-style deploy gate (pytest + eval + replay)
eval/                          Frozen 36 cases + replay runner + results
tests/                         pytest suite (55 tests)
```
