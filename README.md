# Riya: a multilingual voice assistant for car customer support

**Try it:** https://maruti-voice-agent-web.vercel.app

**Live pages:** [call page](https://maruti-voice-agent-web.vercel.app), [admin dashboard](https://maruti-voice-agent-web.vercel.app/admin) (numbers, tests and evidence), [data view](https://maruti-voice-agent-web.vercel.app/data) (bookings, hand-offs and transcripts, personal details masked).

Riya is a real-time voice agent for Maruti Suzuki customers in India. Open the page, press
**Start call** and talk in Hindi, English, Hinglish or Marathi. She answers in your language,
books test drives and services, helps with common car problems, answers questions from Maruti's
official information, and hands you to a person when that is the right thing to do. You can
interrupt her at any time, or tap and type instead of speaking.

It is an independent project, built mostly on free tiers with some paid credits for testing. It is not affiliated with Maruti Suzuki India
Ltd. Centres, time slots, bookings, SMS confirmations and callbacks are simulated, and nothing you
book is real.

## What Riya can do

- **Buy a new car:** model, city, name and mobile, then a showroom visit or a sales callback.
- **Book a test drive** of any of the 17 current models, in 16 cities.
- **Book a service** (free, paid or repair), for the locations that suit you.
- **Change or cancel a booking** using your own mobile number and name.
- **Car problems:** safe checks for common issues, with safety triage and a human callback for emergencies.
- **Facts about all 17 models** from Maruti's official pages: price range, engine, colours, interior, safety, variants.
- **Compare two models, or two variants** (new), for example the top Swift against the top Baleno.
- **Variant summaries:** how many variants, the price span and what the top ones add.
- **Help choosing a car** from your budget, seats, fuel and use, matched to facts and never a ranking, with general fuel guidance.
- **Questions** on warranty, service plans, pricing rules and contacts, answered only from the sourced knowledge base.
- **Hand-over to a person** on request, when the caller is upset, or for anything outside these jobs.
- **Languages:** Hindi, English, Hinglish and Marathi; she follows the caller's language.

The details of each job:

| Use case | What happens |
|---|---|
| **Buy a new car** | Model, city, name and mobile, then a showroom visit slot or a sales callback. |
| **Test drive** | Any of the 17 current models, in 16 cities. She checks the free slots in the demo schedule (simulated), reads the details back once and books only after you say yes. |
| **Service booking** | Free service, paid service or repair. A described fault means repair / inspection. The registration number is optional and validated. Pickup and drop can be added (address captured, the workshop confirms). |
| **Change or cancel a booking** | Found by your own mobile number and name (no reference needed). Move it to another day, time or centre, change the car or problem, or cancel it, after one read-back and your yes. The old row is kept and marked Cancelled or Rescheduled. Someone else's booking can't be changed. |
| **Car problems** | Safe self-checks for 5 common issues (won't start, AC, mileage, Bluetooth, overheating). A real emergency (smoke, brakes failing, stuck on the road) gets safe steps, the roadside number and a human callback at once. A warning sign (spongy brakes, a warning light) gets guidance first, then an offer of an inspection booking or a callback. Crash-rating, NCAP and insurance questions are not emergencies. No DIY repair advice either way. A callback is promised only after a mobile number is captured. |
| **Compare and choose** | Two models, or two variants (for example the top Swift against the top Baleno), from stated facts only: price gap, fuel, gearbox and the features the price page shows. A short variant summary for any model. Needs-based suggestions (budget, seats, fuel, use) ordered by a stated rule, never by Riya's opinion. |
| **Questions** | Answered only from a knowledge base built from Maruti's official websites, with source and date on every entry. If the answer isn't there, she says so. |
| **Human hand-off** | On request, when the caller is upset, or for anything outside these use cases. |

Behaviour rules that matter on a voice call:
- **The caller leads the language.** Riya never switches on her own. She switches only when the caller clearly does, or asks.
- **She never asks twice.** Name, mobile, car and city are remembered for the whole call. A centre the caller names is used as said; Riya never picks one for them. A number that is too short or too long is refused and asked again.
- **Bookings are for the caller only.** Booking on behalf of a friend or family member is refused by design (the person can call for themselves), and so is changing someone else's booking.
- **One short confirmation.** Details are read back once. After booking she says it is confirmed and the details are sent by SMS. The SMS is simulated, shown on screen and logged.
- **Prices:** only the official starting ex-showroom price, with the date it was checked. She always adds that the on-road price depends on city and variant, and offers the nearest dealer. If asked for an on-road price she gives a rough, labelled range for the named model (about 12 to 20 percent above ex-showroom) and says the dealer confirms. Never offers, discounts or EMIs.
- **A proper ending.** When the request is done she asks if there is anything else, then whether your query was resolved, logs that answer with the call, says goodbye and ends the call.
- **Only verified facts.** Riya's tool calls pass validation rules, and her Maruti-specific claims are checked against what her tools returned before they are spoken. Unsupported claims (safety verdicts, opinions, prices, numbers) are blocked. See [docs/GUARDRAILS.md](docs/GUARDRAILS.md).
- **What she says matches what you see.** The side panel shows only what the booking and knowledge tools returned: centres, free times, the booking summary and the confirmation.

## How it works

```
Browser mic --WebRTC--> LiveKit Cloud --> Agent (Python, LiveKit Agents 1.9)
                                            |- Ear:   Sarvam Saaras v4, codemix       -> fallback Deepgram Nova-3
                                            |- Brain: Sarvam 105B + 20 tools          -> fallback Gemini Flash-Lite
                                            |- Voice: Sarvam Bulbul v4 Flash, Simran, in every language -> fallback Gemini TTS
                                            |- Knowledge base (markdown, keyword search)
                                            '- Store (Google Sheet through an Apps Script web app)
```

- **One agent, few tools, rules in code.** Anything that must never go wrong is enforced in Python rather than in the prompt: only slots the demo schedule lists as free (the schedule is simulated), read-back before booking, no booking without a yes, no duplicates, safety escalation, and checking the requested time. See `agent/guards.py` and `agent/usecases/`.
- **Every tool returns a status:** success, no_results, validation_failure, slot_unavailable, service_unavailable or error. Riya never says "booked" unless the booking tool returned BOOKED.
- **Automatic fallbacks.** If a provider errors or runs out of free credit, the call switches to the backup and the page says so.
- **Everything swappable is one line** in [`agent/config.toml`](agent/config.toml). The bookings store, knowledge base, models and use cases each sit behind a small interface. [docs/DECISIONS.md](docs/DECISIONS.md) explains each choice and how to swap it.

Testing tools: open the page with `?review` at the end of the address
(for example `https://maruti-voice-agent-web.vercel.app/?review`) to see which models answered,
per-turn latency and the Flag buttons for marking a wrong reply.

## Where the data lives

| Data | Where | Notes |
|---|---|---|
| **Bookings** | Google Sheet, tab **Bookings** (names, addresses and notes are stored in Latin letters, so they stay searchable) | Columns: Booked at, Booking ID, Type, Date, Time, Name, Phone, Car model, City / Workshop, Details, Call ID, Status (Booked, Updated, Cancelled, Rescheduled to ...), Updated at, Change note. Rows are never deleted. |
| **Human callback requests** | Same sheet, tab **Human handoffs** | Requested at, Call ID, Reason, Name, Phone, Priority. |
| **Call transcripts** | Same sheet, tab **Call transcripts** | Ended at, Call ID, Duration, Models used, Turns, the full transcript as JSON, Issue resolved (yes / no / partly / not_answered / not_asked) and Ended by (agent, caller or time limit). The transcript JSON has every turn, tool call and result, per-turn latency and flagged replies. Phone numbers are masked to the last 2 digits. Each turn keeps the verbatim `text`; a turn that is not plain English also gets `text_en` (translated when the call ends), and the dashboards show it under the original. |
| **Knowledge base** | [`agent/knowledge/maruti_faq.md`](agent/knowledge/maruti_faq.md) | 132 knowledge entries searched on a call: 85 written in this file (all 17 models' fuel types and starting prices, the line-up by type, budget, seating and rough-road facts from official pages, warranty, service and contacts, plus 11 general car explainers such as ADAS, NCAP and hybrids, labelled as general knowledge), and 47 built from the model data when the agent starts (17 facts entries, 17 variant price lists, 13 trim summaries labelled with their review site). Each has a source, verified date, type and status. Entries older than a year are ignored automatically. |
| **Cities, centres, time slots, models** | [`agent/usecases/slots.py`](agent/usecases/slots.py) | Simulated demo data: 16 cities, two centres each, slots every 30 minutes from 9:30 AM to 6:30 PM on all seven days (Sundays included). Today is bookable while a slot is at least 60 minutes away. |
| **How the dashboard numbers are calculated** | [`docs/METRICS.md`](docs/METRICS.md), [`web/metrics.js`](web/metrics.js), [`web/metrics.test.mjs`](web/metrics.test.mjs) | Every /admin figure with its formula, limits and a spoken one-liner; known-answer tests (`node web/metrics.test.mjs`). |
| **Model data gaps** | [`docs/MODEL_GAPS.md`](docs/MODEL_GAPS.md) | Which facts each of the 17 models still lacks (generated from the knowledge data). |
| **Test cases** | [`evals/cases.json`](evals/cases.json), [`evals/catalogue.json`](evals/catalogue.json) | 200 main cases (102 gate every deploy) and a 65-case use-case catalogue (the original 50 plus 15 cases from live-call feedback). The counts are checked against these files on every pull request (`python -m scripts.doc_counts`). |
| **Test results** | GitHub Actions run logs and artifacts; summary in [docs/RESULTS.md](docs/RESULTS.md) | Each eval run prints a scorecard and uploads `evals/results/`. |
| **Dashboards** | [`/admin`](https://maruti-voice-agent-web.vercel.app/admin) and [`/data`](https://maruti-voice-agent-web.vercel.app/data) on the live site | Read-only, personal details masked, times in Indian time. /admin has Overview and "Tests and evidence" (the rollout-readiness questions with proof and gaps). |
| **English voice samples** | [`/voices/`](https://maruti-voice-agent-web.vercel.app/voices/) on the live site | The voice comparison: each candidate voice, time to first audio and clarity. |
| **Agent logs** | LiveKit Cloud dashboard (Agents) | Server logs for each call. |
| **Local development** | `data/store.json` (git-ignored) | Used instead of the sheet when `backend = "json"` in `config.toml`. |

**How the sheet is connected.** The sheet holds a small Apps Script, [`docs/sheets_apps_script.js`](docs/sheets_apps_script.js), deployed as a web app. The agent posts bookings, hand-offs and transcripts to that web app with a shared secret word. It also reads taken slots, booking status and a caller's own bookings from it, and marks bookings cancelled or rescheduled. The web app URL and the secret word are stored only as deployment secrets (`SHEETS_WEBAPP_URL`, `SHEETS_SECRET`), never in this repository. No Google service account is used.

**Who can see it.** Only the sheet owner, plus anyone they share it with. The Bookings and Human handoffs tabs contain the phone numbers callers gave, so share the sheet view-only with specific people. To show it more widely, share a copy with the Phone column removed.

## Run it yourself

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your Sarvam, LiveKit, Google and (optional) Deepgram keys
python -m agent.main download-files
python -m agent.main dev        # the agent joins rooms on your LiveKit project
python -m pytest tests          # 198 unit tests of the hard rules, no keys needed
python -m scripts.doc_counts    # checks every test count quoted in the docs
python -m evals.run_text_evals --llm sarvam --judge gemini --only regression
```

For bookings in your own Google Sheet, paste `docs/sheets_apps_script.js` into the sheet's Apps
Script editor and deploy it as a web app. Then set `SHEETS_WEBAPP_URL` and `SHEETS_SECRET`.
Without them, set `backend = "json"` in `config.toml`.

**Deploys.** A push to `main` that changes the agent first runs the unit tests and every regression
case against the real models. If any hard check fails, the deploy stops. Otherwise the agent goes to
LiveKit Cloud (`.github/workflows/deploy-agent.yml`). Vercel serves `web/`.

## Layout

| Path | What |
|---|---|
| `agent/main.py` | Entry point: the agent, prompt, per-turn language and guards, call limits, transcript logging |
| `agent/language.py` | Which language to reply in (caller-led), and the voice language code |
| `agent/guards.py` | Moments where code forces a tool call (safety, confirming a yes, troubleshooting topics) |
| `agent/usecases/` | One file per use case (instructions and tools); `booking_flow.py` holds the shared booking steps |
| `agent/knowledge/` | Knowledge base file and search |
| `agent/stores/` | Storage interface, Google Sheets and local JSON implementations |
| `agent/providers/registry.py` | Speech-to-text, LLM and text-to-speech providers by name, with fallback |
| `web/` | The public page and the token endpoint (rate-limited) |
| `evals/` | Test cases, runner (tool checks plus an LLM judge), call-to-test-case converter, speech-to-text experiments |
| `tests/` | Fast unit checks of the hard rules |
| `docs/` | Decisions, changelog, results, improvement loop, case study, cost model, sheet script |

## Documents

- [docs/ARCHITECTURE_AND_REASONING.md](docs/ARCHITECTURE_AND_REASONING.md): every key choice with the options considered, why, measurements, gaps and what would change it
- [docs/CASE_STUDY.md](docs/CASE_STUDY.md): problem, users, journeys, design, evaluation and roadmap
- [docs/DECISIONS.md](docs/DECISIONS.md): every design decision, the trade-off, and how to swap each piece
- [docs/RESULTS.md](docs/RESULTS.md): measured test results and the speech-to-text experiment
- [docs/CHANGELOG.md](docs/CHANGELOG.md): what changed and why, newest first
- [docs/IMPROVEMENT_LOOP.md](docs/IMPROVEMENT_LOOP.md): how mistakes from real calls become tests and fixes
- [docs/PILOT_PLAN.md](docs/PILOT_PLAN.md): phases, go and no-go gates, success metrics, privacy and what changes at scale
- [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md): cost per call against a human agent
- [docs/GUARDRAILS.md](docs/GUARDRAILS.md): how facts, safety and language are checked in code

Not affiliated with Maruti Suzuki India Ltd. Car facts come from Maruti's public websites, checked on 5 Dec 2026. Bookings are not real.
