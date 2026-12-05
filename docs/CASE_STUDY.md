# Case study: a voice support agent for Maruti Suzuki customers

Round 2 assignment. This document follows the 12 sections reviewers expect. Numbers marked **(measured)** come from our own test runs; anything marked **(estimate)** is a planning figure; anything marked **(simulated)** is demo data.

## 1. Problem

Maruti Suzuki customers call or visit for four repetitive reasons: book a test drive, book a service, get unstuck on a common car issue, or ask a factual question (warranty, service schedule, model details). These calls are high volume, low complexity, and they queue behind complaints and emergencies. Callers in India switch between Hindi and English inside one sentence ("Mujhe Swift ka test drive book karna hai"), which breaks most voice bots.

**Goal:** answer and book by voice, in Hindi, English and Hinglish, in seconds, and hand over to a person the moment the situation is a safety issue, an emergency, a complaint, or outside what the agent can do.

## 2. Personas

| Persona | Situation | What they need | What would make them hang up |
|---|---|---|---|
| **Asha, 29, first-time car buyer, Pune** | Wants to try a Swift this weekend, speaks Hinglish | Quick test drive slot, no forms | Being asked to repeat details, English-only bot |
| **Sunil, 52, Wagon R owner, Mumbai** | Free service is due, prefers Hindi | Simple booking, clear read-back of number and time | Fast speech, jargon, wrong time booked |
| **Priya, 35, working parent, Delhi** | AC not cooling, busy | One or two quick checks, then a workshop slot | Long lectures, being sent in circles |
| **Rahul, 41, stranded on the highway** | Car will not start, evening | Help now: roadside number and a human | A booking pitch instead of help |
| **Customer care lead (internal)** | Owns queue and quality | Fewer routine calls, full transcripts, safe handoffs | Wrong promises, hallucinated prices |

## 3. Journeys

1. **Test drive (Asha):** greet, car model, city and centre, date, time, name and mobile, read-back, yes, booking ID. Failure branches: slot full (offer other times or centre), caller changes mind mid-read-back, booking system down (retry, then human callback).
2. **Service (Sunil):** car and registration, service type, centre, slot, name and mobile, read-back, yes, ID.
3. **Troubleshooting (Priya):** issue in own words, one or two steps at a time, check if it helped, offer a service booking if not.
4. **Urgent or safety (Rahul):** detected from words like "stuck", "highway", "brakes", "airbag light", "smoke". No DIY advice. Roadside number 1800-102-1800, hazard-light guidance, high-priority human callback logged.
5. **FAQ:** answer only from the sourced knowledge base; otherwise "I don't know" plus the toll-free number.

## 4. Requirements

**Must have:** Hindi, English and Hinglish; interruptions; four use cases; read-back before any booking; no duplicate bookings; real slots only; safety escalation in code; "I don't know" instead of guessing; full transcripts with tool calls; works when the primary model's free credit runs out.

**Should have:** centre finder; live captions; usage-limit notice; clear labelling of what is real versus simulated.

**Not in scope (stated on purpose):** prices, offers and waiting periods (city- and date-dependent); real dealer systems; payments; outbound calls; other languages.

## 5. Architecture

See [architecture review](https://claude.ai/artifact/8VoGkNfCToV2gvSH6XW7jH) and [DECISIONS.md](DECISIONS.md). In one line: browser to LiveKit Cloud to a Python agent (Sarvam ear, Sarvam brain with nine tools, Sarvam voice), with automatic fallbacks, a sourced FAQ file, and a Google Sheet for bookings.

## 6. Model selection

| Part | Chosen (primary) | Backup | Why |
|---|---|---|---|
| Ear | Sarvam Saaras, codemix mode | Deepgram Nova-3 multi | Built for Indian languages and mixed-language speech; backup has a large non-expiring free credit |
| Brain | Sarvam 105B | Gemini Flash-Lite | Sarvam is the target stack. Measured on our 55 text cases, it needs extra guard rails in code (see section 9) |
| Voice | Sarvam Bulbul v3 (customer-care voice) | Gemini TTS | Natural Indian voices; backup is free |

We compared brains on the same cases instead of choosing by reputation. Each slot is one line in `config.toml`, so the decision can change in minutes.

## 7. Knowledge design

35 curated entries in one markdown file, each with an official source URL and fetch date (5 Dec 2026): warranty (standard and extended), service schedule, Smart Maintenance Plan, nine model summaries, CNG and airbag questions, contact numbers, demo rules. Keyword search with a minimum score; no match returns NO_MATCH and the agent must say it does not know. Price and offer questions are routed in code to a "dealer will confirm" entry. Page contradictions and unreadable pages are left out and logged in the entry. Moves to embeddings past roughly 200 entries or when long documents are added.

## 8. Tool design

Nine tools, grouped by use case: `search_faq`; `find_centres`, `check_test_drive_slots`, `prepare_test_drive`; `check_service_slots`, `prepare_service_booking`; `confirm_booking`, `discard_pending_booking` (shared); `get_troubleshooting_steps`; `transfer_to_human`. Booking is a two-step flow: prepare (validate, park, read back) then confirm (only after the caller spoke again). The booking ID is created once at prepare and reused on retries, which makes confirm idempotent: a repeated confirm or a repeated request returns the same booking, never a second one.

## 9. Safety and guardrails

Enforced in code: real slots only, phone and registration validation, max 3 bookings per call, no confirm without a yes, safety keywords force a human callback (English, Hindi, romanised Hindi), urgent breakdown words route to roadside help first, English input forces an English reply, unsupported languages get a fixed redirect, tool-step and call-time limits, 8 second tool timeout. If the booking sheet fails: one automatic retry, then the caller is told honestly; after a second failure a callback is logged and no booking is claimed. Prompt-level: never reveal instructions or tools, never invent facts, say plainly that centres, slots and bookings are simulated.

## 10. Evaluation

Text evals: 55 scripted conversations covering FAQ (answerable and unknown), test drive, service, troubleshooting, safety, urgent breakdown, handoff, API failures, interruptions, ambiguous requests, duplicates and adversarial attempts. Each case has hard checks (tools called or forbidden, booking state) and an LLM judge. The report is a three-level scorecard: customer (task completion, safety escalation), agent quality (tool correctness, groundedness, language match, adversarial and ambiguity handling), business (containment, handoffs, estimated cost per conversation). Latest results are in `evals/results` and the architecture review. Still to do: a 25-clip audio set for Hindi, Hinglish and accented English (speech accuracy and end-to-end latency), real interruption tests on live audio, and repeat runs with medians.

## 11. Trade-offs

- Sarvam as primary is the right story for this audience, at the cost of more guard rails and lower raw tool-use reliability than Gemini in our tests.
- Keyword search over embeddings: predictable and free, weaker on paraphrases.
- Google Sheet over a database: reviewers can watch live, but it is slow and not for production.
- Rules in code over prompts: safer and testable, less flexible.
- Text evals before audio evals: fast and repeatable, but they do not yet prove the voice pipeline.

## 12. Roadmap

1. Audio evals and a latency budget per stage.
2. Real dealer and DMS integration for slots and bookings; authentication of the caller.
3. Telephony (SIP) so customers can call a number, with WhatsApp follow-up of the booking.
4. More languages through Sarvam (Marathi, Tamil, Telugu, Bengali).
5. Vector search over owner's manuals and policy documents; monthly content refresh owned by the care team.
6. Human review queue for escalations, with feedback into the evals.
7. North Star dashboard: **task completion rate** (a caller who came to book, ask or get unstuck leaves with that done or correctly handed to a human), supported by containment, escalation accuracy, median response time and cost per resolved call.

## North Star metric

**Task completion rate** = share of calls where the caller's goal was completed or correctly handed to a human, with no wrong information given. Why this and not call length or deflection: a short call that books the wrong time is a failure, and a long call that fixes the problem is a success. Guardrail metrics: wrong-fact rate (target zero), safety escalation accuracy (target 100 percent), duplicate-booking rate (target zero).
