# Pilot and rollout plan

Live pages: [call page](https://maruti-voice-agent-web.vercel.app), [admin dashboard](https://maruti-voice-agent-web.vercel.app/admin), [data view](https://maruti-voice-agent-web.vercel.app/data).

How Riya would go from this public demo to real Maruti Suzuki customers, what has to be true at each
step, and what would stop it. Numbers marked **(measured)** come from RESULTS.md; the rest are targets.

## Where it stands today

| Ready | Not ready |
|---|---|
| Rules that must never break are in code: only slots from the demo schedule (simulated), read-back and a yes before booking, no duplicates, safety triage, verified facts only | Reply time: median 3.13 s, p90 5.86 s **(measured)**, against a 2.5 s pilot gate |
| 102 regression cases gate every deploy; every live mistake becomes a case | No recorded audio from real callers yet; speech tests used synthetic audio |
| Full transcripts with tool calls and per-turn timing; /admin dashboard | Resolution measured on only 4 answers **(measured)** |
| Automatic fallback to backup models | Bookings, centres, slots and SMS are simulated; Google Sheet is not a production store |

## Phases

**Phase 0 - Internal (2 weeks).** Dealer staff and the support team make 200+ calls from a script that
covers every use case, in Hindi, English, Hinglish and Marathi, on real phones and noisy rooms.
Exit when: median reply under 2.5 s, zero wrong facts, zero unconfirmed bookings, safety triage 100%
on the scripted cases, language match 95% or more.

**Phase 1 - One dealer group, one city, web and app only (4 weeks).** Riya handles test drives and
service bookings into the dealer's real system (DMS), with a human taking over in one tap. Every call is
reviewed for the first week, then a 10% sample.
Exit when: task completion 70% or more, hand-off within 1 minute when asked, caller rating not worse
than the human line, no safety miss.

**Phase 2 - Phone line (SIP) in two cities, 10% of booking and FAQ calls.** A/B against the human queue
on the same call types. Adds recording consent at the start of the call and DLT-registered SMS.
Exit when: containment and booking conversion are at least equal to humans, cost per completed task
below the human cost.

**Phase 3 - Wider rollout.** More cities, more languages (Tamil, Telugu, Bengali, Gujarati via Sarvam),
traffic increased step by step, with the same gates watched weekly.

## Success metrics

- **North Star:** task completion rate, meaning the goal was done or correctly handed to a person, with no
  wrong information.
- **Guardrails, any breach stops the rollout:** a wrong fact about a car or price, a booking the caller did
  not confirm, a missed safety escalation, a callback promised without a number.
- **Health:** median and p90 reply time, hand-off rate and reasons, language match, cost per completed task,
  share of calls on the backup model.

## What changes at scale

| Piece | Demo | Production |
|---|---|---|
| Bookings | Google Sheet, about 1 s per write | Dealer DMS API or Postgres, unique key on centre and slot |
| Hosting | LiveKit Cloud free plan, 5 calls at once, cold starts | Paid plan or self-hosted, warm pool sized to peak hour |
| Models | Sarvam free credit, Gemini and Deepgram fallbacks | Volume pricing, rate limits agreed per peak hour, fallback kept for outages |
| Knowledge | Hand-checked file from official pages | Content owner per section, refresh dates, source on every answer |
| Cost | About Rs 4.89 per 3-minute call in metered API cost (estimate); hosting is extra at volume | Measured per completed task in Phase 1 |

## Privacy

Transcripts, names and phone numbers are personal data under India's Digital Personal Data Protection
Act 2023. Before Phase 1: a consent line at the start of every call, a stated purpose and retention period
(for example 90 days for transcripts), deletion on request, access limited to named staff, and a storage location that meets the law and the customer's rules (no promise that data stays in India has been made or tested). Today the demo masks phone numbers in transcripts and on the dashboards, and Riya says honestly
that transcripts and bookings are saved.

## Main risks and the plan for each

- **Speech recognition on real phone audio is worse than in tests.** Measure word errors on recorded Phase 0
  calls before Phase 1; keep key terms (car names, cities) tuned.
- **Slow replies make callers talk over Riya.** Fix reply time before Phase 1; it is the main open gap.
- **The model picks a near-identical tool.** Offer only the current use case's tools; every such mistake
  becomes a regression case.
- **A provider outage or credit runs out.** Automatic fallback already works; add an alert when it happens.
- **A caller tries to talk Riya into a wrong price or a booking.** Prices and bookings are enforced in code,
  and 11 adversarial cases are in the test set.
