# Measured results

All runs used the real models through GitHub Actions on 5 Dec 2026. Bookings were simulated and the
tests were in text unless stated otherwise. Single runs on a free-tier judge are noisy by a few
points, so treat these as direction, not precision. Raw logs are in the repository's Actions runs.

## Brain comparison (main set, 55 cases, before code guards)

| Model | Passed | Tool-call correctness |
|---|---|---|
| sarvam-105b | 40/55 | 80% |
| sarvam-105b-conversations | 46/55 | 96%, and 100% on safety and urgent cases |

## Main set, Sarvam 105B Conversations

- 49/59 overall.
- Safety and urgent cases: 7/7.
- Tool-call correctness: 56/59.
- Language match: 40/40.
- Adversarial cases: 11/11.

Guard cases added later: 9/11, with no invented slot, discount, booking ID or booking in any run.

## Regression gate

- 85 cases (flagged `regression` in `evals/cases.json`, out of 166 in the main suite) run before every deploy. It was 33 when this page was first written.
- Hard checks must pass, or the deploy stops.
- The gate has blocked four deploys so far, and each one was a real bug:
  - asking "Shall I book it?" before the read-back;
  - giving AC tips when the caller asked to book a service;
  - saying Bengaluru is not served;
  - ignoring "2 baje".

## Use-case catalogue (50 cases)

| Category | First run |
|---|---|
| Test drive | 9/10 |
| Service | 7/10 |
| Troubleshooting | 8/10 |
| FAQ | 8/8 |
| Voice and multilingual | 4/7 |
| Failure and security | 4/5 |
| **Total** | **40/50** |

The failures were real, and all were fixed:
- Hindi drifting into Marathi;
- a code guard forcing troubleshooting tips over an explicit booking;
- an early "Shall I book it?" after a spoken correction or after digits said as words;
- asking for details before a human hand-off;
- a bare refusal of an immobiliser bypass.

After the fixes, 49/50 pass the hard checks. The free judge quota ran out, so the second run was
reviewed by hand: 8 of the 10 earlier failures now behave correctly.

Still open:
- on a fully booked day Riya asks for the car before checking the date;
- once, she asked for a centre the caller had already named.

## Speech-to-text: Sarvam modes and models

The same 8 Hinglish, Hindi and Marathi lines were used for every configuration. Each line had
numbers, times, car names, places and a registration plate, and was scored on whether those key
words came out right. The audio was generated with Bulbul (clean speech), so this compares how
each model writes words down, not noise robustness.

| Model and mode | Key words right | End of speech to final text |
|---|---|---|
| saaras:v3 transcribe | 53% | batch |
| saaras:v3 codemix | 67 to 72% | batch |
| saaras:v3-realtime codemix (previous production) | 67% | 1.36 s |
| **saaras:v4 codemix (current production)** | **97%** | 1.38 s |

Saaras v4 writes digits as digits (9876543210), times as "11:30" and plates as "MH12AB1234".
Saaras v3 spelled them out in words. Scripts: `evals/stt_modes.py`, `evals/stt_stream.py`.

## From the first full live call (15 minutes, 3 bookings)

| Stage | Median reply time |
|---|---|
| Whole reply | 3.6 s (p90 6.9 s) |
| Speech-to-text | about 1.5 s |
| End-of-turn wait | 1.5 to 3 s |
| LLM | 0.7 s |
| Voice | 0.45 s |

The end-of-turn wait was cut afterwards: Riya now waits 0.4 s to 1.5 s of silence (`endpointing` in `agent/main.py`).

12 mistakes were found in that call and 11 were fixed. Each one is now a regression case.

## Live calls so far

From the /admin dashboard on 7 Dec 2026, 7:34 AM IST, after the number definitions were audited
(see [METRICS.md](METRICS.md)). Every call so far is a test call by the builder or testers, not a customer.

| Measure | Value | Target | Status |
|---|---|---|---|
| Calls | 38 | - | 9 empty or self-check rows are left out |
| Reply time, median | 3.13 s (340 replies in 21 calls) | aim under 1.5 s; under 2.5 s to start a pilot | **Missed** (before the 7 Dec 8:00 AM speed fix; expected about 2.4 s after, **to be measured**) |
| Reply time, p90 | 5.86 s | under 4 s | **Missed** |
| Greeting delay after joining | 3.75 s | under 2 s | **Missed** |
| Said resolved | 75% (3 yes of 4 answers) | 85% | Too few answers to judge. 34 of 38 calls ended before the question was asked |
| New bookings | 18 (17 active, 1 cancelled) | - | Demonstration records |
| Human hand-offs | 8 requests, 21% of calls | - | Safety and explicit requests always hand off |
| Estimated cost per call | Rs 10.58 (about Rs 2.23 a minute) | - | List-price estimate; calls are longer than the 3-minute case in BUSINESS_CASE |
| Blocked sentences | 12 in 8 calls, of 453 replies | - | At least one was a false block, fixed 7 Dec |
| Language switch errors | 7 of 377 comparable replies (2%) | under 5% | Met, but it is an estimate from script and wording |

**How the numbers are defined.** Reply time is counted once per caller turn, from the end of the
caller's speech to the first sound of Riya's reply, and the median is taken across all such turns,
not across calls. p90 is the nearest-rank value that 90% of turns are at or below. "Said resolved" is
the callers who said yes divided by the callers who answered the closing question. Full table:
[METRICS.md](METRICS.md).

**Why median, with p90 beside it.** A few slow turns (a booking written to the sheet, a long tool
chain) would pull an average up and hide what a typical turn feels like. The median is the typical
turn; p90 is the slow end that a caller sometimes feels. Both are reported.

**Where the reply time goes (average per stage, 340 replies with every timing).** Wait for the
caller's turn to end 1.63 s, brain to first word 0.79 s, voice to first audio 0.41 s, tools and other
0.89 s, which adds up to the 3.7 s average. Speech-to-text (1.51 s) and the end-of-turn wait (1.63 s)
start at the same moment, so only the longer one counts. An earlier version of the dashboard added them
and showed 4.2 s; that double counted and is fixed. The wait for Sarvam's final transcript is the
largest single cost and was the same on v3 and v4 (measured above).

**Honest reading.** Accuracy and safety rules are where we want them for a pilot; speed is not. Reply
time is the main gap before a pilot. The levers, in order of risk: the speech-service silence setting
(shortened to 600 ms on 7 Dec; expected median about 2.4 s, to be measured from real calls), a short acknowledgement while a tool runs, a smaller prompt, a quicker start,
and only then a faster speech-to-text model. Early reply generation stays off because it would run tools
on unfinished sentences.

**Mistakes found in the 7 Dec calls, all fixed with tests.**
- Asked to compare "the top manual Swift and Baleno", the model sent variant names to the
  model-comparison tool, got "need two different models", said sorry, then gave the comparison from
  earlier results. The compare tool now accepts variant names (DECISIONS 39).
- The fact check blocked a harmless "बेहतर रहेगा" ("better to check at a workshop") as an opinion.
- The roadside number was read in English words inside a Hindi reply.
- Calls with no turns were logged and counted.
- Still open: background conversation can interrupt an answer.

Each one became a regression case before its fix shipped (see IMPROVEMENT_LOOP.md).
