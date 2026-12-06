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

The end-of-turn wait was cut from 3.0 to 2.0 s afterwards.

12 mistakes were found in that call and 11 were fixed. Each one is now a regression case.
