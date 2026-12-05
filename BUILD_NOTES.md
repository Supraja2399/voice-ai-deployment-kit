# Build notes — Voice AI Deployment Kit (Hatch FDE proof)

## Design decisions

- **Hatch-shaped, not Telnyx-shaped.** The existing Voice AI
  Receptionist proof (Telnyx) simulates a CPaaS call-control webhook
  loop for a clinic. This kit is a different system for a different
  client shape: a home-services business (fictional Blue Ridge Heating
  & Air, Richmond, VA), a mock CRM with customers/jobs/slots, lead
  qualification (service, urgency, service area), and a **replay
  harness** — the eval tooling the Hatch posting explicitly names
  ("harnesses that replay production calls end-to-end"). The graph,
  tools, guardrails, and eval cases were written fresh; only the
  TF-IDF retrieval, approval-gate, and extractive-adapter patterns
  were carried over.
- **Call memory.** The agent carries context (customer name, town,
  service) across turns within one call, so a booking spread over
  several turns resolves — e.g. "My name is Maria Santos, I live in
  Richmond." followed by "Book an AC repair for December 4 at 10am."
  The API keeps context per call session; the replay harness keeps it
  per transcript.
- **Introductions are answered, not refused.** An introduction-only
  turn has nothing to retrieve, so the Router acknowledges it with a
  fixed template sentence instead of failing the confidence check.
  No citation is needed: it makes no factual claim.
- **Safety is a first-class route.** A gas smell escalates to a human
  with instructions to leave the house and call the gas company / 911
  — it is never booked as a routine visit.
- **Out-of-area is a refusal, not a booking.** A booking request from
  a town in AREA-002 (Charlottesville, Virginia Beach, Norfolk,
  Roanoke, Fredericksburg) is refused with `out_of_service_area`.
- **No invented prices or slots.** The Verifier checks every dollar
  amount in a draft against the retrieved documents and every
  date/time against the caller's words, the parsed booking details, or
  the retrieved documents.
- **Availability is advisory, never a booking.** The HumanGate checks
  the mock CRM schedule read-only and tells the caller whether the
  requested time is open; the booking itself still waits for human
  approval.

## Fixes made while the eval was red (code fixed, cases untouched)

1. `ToolRegistry.call()` took a parameter named `name`, which collided
   with the `name=` kwarg of `lookup_customer`. Renamed to `tool_name`.
2. "What is the cancellation policy?" refused for low confidence: no
   KB document contained the token "cancellation" (only "cancelled").
   Added the phrase "The cancellation policy is simple:" to POL-002 —
   a data fix, not a case edit.
3. Multi-turn bookings lost the customer name: the name was only
   parsed on booking turns, but callers introduce themselves on an
   earlier turn. Added per-call context (customer/town/service) to
   `ask()`, the API session, and the replay harness.
4. Introduction turns ("My name is Maria Santos, I live in
   Richmond.") refused for low confidence: the name and town appear in
   no KB document. Added the `introduction` route in the Router.
5. Case-insensitive name regex over-matched: with `re.I`, `[A-Z]`
   matched lowercase letters, so "for Maria Santos on December"
   captured "Maria Santos on December" as the name. Scoped the
   case-insensitive flag to the intro phrase only
   (`(?i:my name is|this is|for|i am|i'm)`); the name capture stays
   capitalised.
6. Replay scoring checked keywords only on the final turn, but a
   transcript's expected keywords can be answered on an earlier turn
   (T-07: warranty, then service area). Keywords and citation checks
   now span all turns of the transcript.
7. `EMERGENCY_KEYWORDS` missed the phrasing "smell gas" (only "gas
   smell" / "smell of gas"). Added "smell gas".

## Verified numbers (clean-shell re-run, Dec 1, 2026)

- pytest: **55/55 passed**
- Frozen eval: **36/36 passed** — 12/12 factual, 12/12 grounding,
  12/12 guardrail
- Citation coverage: **22/22 (100%)** on answered turns
- False automatic actions: **0**
- Replay harness: **12/12 passed** — qualification accuracy 12/12,
  booking correctness 5/5, grounding 2/2
- Deploy gate: **PASS**
- Live API smoke test: /health, /calls (info + booking), /replay,
  /tools all returned correct results via uvicorn on port 8123
- Cost: **$0**
