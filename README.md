# Maruti Suzuki voice support agent (demo)

**Live demo:** https://maruti-voice-agent-web.vercel.app

A real-time voice agent for Maruti Suzuki customer support. Open the web page, press **Start call**,
and speak in Hindi, English or Hinglish. You can interrupt it at any time.

It does four things:
1. **Test drive booking** - model, city, date, time, name, mobile; reads it back and books only after you say yes.
2. **Service booking** - free / paid / repair, with registration number; same read-back.
3. **Troubleshooting** - 5 common issues (won't start, AC, mileage, Bluetooth, overheating). Safety issues
   (brakes, airbags, steering, warning lights, smoke, leaks) get **no** DIY advice and go straight to a human callback.
4. **FAQs** - answered only from a small, sourced knowledge base. If the answer isn't there, it says so.

Bookings, human-callback requests and full call transcripts (with every tool call and per-turn latency)
land in a Google Sheet.

## How it works

```
Browser mic --WebRTC--> LiveKit Cloud --> Agent (Python, LiveKit Agents)
                                            |- Ear:   Sarvam Saaras (codemix)   -> fallback Deepgram Nova-3
                                            |- Brain: Sarvam 105B + 9 tools     -> fallback Gemini Flash
                                            |- Voice: Sarvam Bulbul             -> fallback Gemini TTS
                                            |- Knowledge base (markdown + keyword search)
                                            '- Store (Google Sheet via Apps Script)
```

Everything swappable lives in [`agent/config.toml`](agent/config.toml). See [docs/DECISIONS.md](docs/DECISIONS.md)
for why each choice was made and how to swap it.

## Layout

| Path | What |
|---|---|
| `agent/main.py` | Entry point: builds the one agent, session, logging, limits |
| `agent/config.toml` | Model chains, store, knowledge base, enabled use cases, limits |
| `agent/providers/registry.py` | STT / LLM / TTS providers by name, with automatic fallback |
| `agent/usecases/` | One file per use case (instructions + tools). `slots.py` holds the booking rules |
| `agent/knowledge/` | FAQ markdown + search |
| `agent/stores/` | Storage interface, Google Sheets and local JSON implementations |
| `web/` | The public page and a token endpoint (Vercel) |
| `evals/` | 55 scripted conversations (API failures, interruptions, ambiguity, urgent, duplicates, adversarial) + runner with tool checks and an LLM judge |
| `tests/` | Fast checks of the hard rules (no keys needed) |
| `docs/` | Decision log, eval report, business case, Sheet script |

## Run it yourself

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in keys
python -m agent.main download-files
python -m agent.main dev        # agent joins rooms on your LiveKit project
python -m pytest tests          # rule checks
python -m evals.run_text_evals --llm sarvam --judge gemini
```

Deploys: pushing to `main` deploys the agent to LiveKit Cloud (`.github/workflows/deploy-agent.yml`);
Vercel serves `web/`.

## What is real and what is simulated

- **Verified:** Maruti facts (warranty, extended warranty, service schedule, Smart Maintenance Plan, nine model summaries), each from an official page with its URL and fetch date (5 Dec 2026) in `agent/knowledge/maruti_faq.md`.
- **Simulated:** centres, appointment slots, booking IDs, human callbacks.
- **Never quoted:** prices, offers, waiting periods.

Product spec (PRD and agent behaviour): https://claude.ai/artifact/7Uru7xcnX17eNnEyRTq5am

See also [docs/CASE_STUDY.md](docs/CASE_STUDY.md) (personas, journeys, North Star, 12-section case study), [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/BUSINESS_CASE.md](docs/BUSINESS_CASE.md). What changed and why: [docs/CHANGELOG.md](docs/CHANGELOG.md); how Riya improves: [docs/IMPROVEMENT_LOOP.md](docs/IMPROVEMENT_LOOP.md).

Independent demo, not affiliated with Maruti Suzuki India Ltd. Bookings are not real.
