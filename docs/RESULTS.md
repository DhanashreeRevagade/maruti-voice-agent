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

From the /admin dashboard on 7 Dec 2026, 6:50 AM IST, over every call logged since 5 Dec.

| Measure | Value | Target | Status |
|---|---|---|---|
| Calls logged | 47 | - | Includes a test row and a few empty calls (opened, no speech), so about 40 real calls |
| Reply time, median | 3.17 s | under 2.5 s to start a pilot, 1.5 s aim | **Missed** |
| Reply time, p90 | 6.04 s | under 4 s | **Missed** |
| Time from joining to the greeting | 3.75 s | under 2 s | **Missed** |
| Said resolved | 4 of 5 asked (80%) | 85% | Too few answers to judge: the question is asked only when a call ends normally |
| Bookings | 18 | - | Simulated |
| Human hand-offs | 8 | - | |
| Sentences blocked by the fact check | 12 | - | Includes at least one false block (see below) |

**Why median, with p90 beside it.** A few slow turns (a booking written to the sheet, a long tool
chain) would pull an average up and hide what a typical turn feels like. The median is the typical
turn; p90 is the slowest one in ten, which is what an unhappy caller remembers. Both are reported.

**Where the reply time goes (median per stage).** Speech-to-text final text 1.52 s, end-of-turn
decision 1.54 s, brain to first word 0.74 s, voice to first audio 0.36 s. The first two are measured
from the same moment (the caller stops speaking) and run at the same time, so they must not be added
up: the caller waits about 1.5 s for the turn to end, then about 1.1 s for the first audio, plus tool
time on turns that look something up. The 1.5 s wait for Sarvam's final transcript is the largest
single cost and the same in v3 and v4 (measured above).

**Honest reading.** Accuracy and safety rules are where we want them for a pilot; speed is not. Reply
time is the main gap before a pilot. The levers, in order of risk: start the reply on the interim
transcript (preemptive generation), a short acknowledgement while a tool runs, a pre-recorded greeting,
fewer two-step tool turns, and only then a faster speech-to-text model.

**Mistakes found in the 7 Dec calls.**
- Asked to compare "the top manual Swift and Baleno", the model sent variant names to the
  model-comparison tool, got "need two different models", said sorry, then gave the comparison from
  earlier results. Root cause: two near-identical tools (`compare_models`, `compare_variants`).
- The fact check blocked a harmless "बेहतर रहेगा" ("better to check at a workshop") as an opinion,
  so the caller heard only "जी, यह".
- Background conversation interrupted the answer about interiors.
- The roadside number was read in English words inside a Hindi reply.
- One call was logged twice with no turns.

Each one becomes a regression case before its fix ships (see IMPROVEMENT_LOOP.md).
