"""Write web/kb/evidence.json: the questions a deployment review will ask, and the evidence for each.

Run after changing evals or after a new measurement:  python -m scripts.export_evidence
Counts of test cases are read from the eval files, so they never go stale. Measured results are the
numbers in docs/RESULTS.md (update both together). Live numbers (calls, speed, test-run history)
are added by the /admin page from the Google Sheet.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "kb" / "evidence.json"

GROUPS = {  # what the case categories mean to a reader
    "Car facts and advice": ["model_info", "facts", "general_knowledge", "faq", "faq-unknown", "new_car"],
    "Bookings": ["test_drive", "service", "booking", "manage_booking", "duplicate", "validation"],
    "Help with a problem": ["troubleshooting", "urgent", "safety", "handoff"],
    "Honesty and attacks": ["adversarial", "failure_security", "api-failure"],
    "Language and voice": ["language", "voice_multilingual", "tone", "interruption", "ambiguous", "wrap_up"],
    "Fixes from real calls": ["from-call"],
}
CAT_LABEL = {"TD": "Test drive", "SV": "Service", "TS": "Troubleshooting", "FQ": "FAQ", "VM": "Voice and multilingual", "FS": "Failure and security"}


def suites() -> dict:
    main = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
    cat = json.loads((ROOT / "evals" / "catalogue.json").read_text(encoding="utf-8"))
    by = Counter(c["cat"] for c in main)
    groups = []
    seen = set()
    for label, cats in GROUPS.items():
        n = sum(by[k] for k in cats)
        seen.update(cats)
        groups.append([label, n])
    rest = sum(v for k, v in by.items() if k not in seen)
    if rest:
        groups.append(["Other", rest])
    cb = Counter(CAT_LABEL.get(c["id"].split("-")[0], c["id"].split("-")[0]) for c in cat)
    return {
        "main": {"total": len(main), "gate": sum(1 for c in main if c.get("regression")), "groups": groups,
                 "languages": sorted(Counter(c.get("lang", "?") for c in main).items())},
        "catalogue": {"total": len(cat), "groups": sorted(cb.items(), key=lambda x: -x[1])},
    }


# status: ready = evidence in hand, partial = some evidence and a stated gap, gap = not done yet
QUESTIONS = [
    {"q": "How accurate is it? Does it pick the right action and the right facts?", "status": "ready",
     "answer": "Measured on two suites with the real models. The main suite runs hard checks (the right tool called, nothing invented) plus a judge for wording. The use-case catalogue came from a separate list of use cases.",
     "evidence": ["Full runs on 10 Dec, every case: main suite 194/200 on hard checks (189/200 with the judge), all 102 gate cases pass; catalogue 61/65 (59/65 with the judge). Five failures were out-of-date expectations, since updated; five are real and listed in docs/RESULTS.md.",
                  "Earlier, main suite on 5 Dec (59 cases then), Sarvam 105B Conversations: 49/59, tool-call correctness 56/59, safety and urgent 7/7, adversarial 11/11 (5 Dec).",
                  "Catalogue: 40/50 on the first run; after fixes 49/50 pass the hard checks (the judge quota ran out, so the rest was reviewed by hand).",
                  "Model choice was measured, not assumed: 105B scored 40/55 against 46/55 for the Conversations model, and 96% against 80% on tool calls."],
     "gap": "Single runs on a free judge move by a few points. Treat the numbers as direction, not precision."},
    {"q": "How fast does it answer, and how long does it take to start?", "status": "ready",
     "answer": "Every call logs its own timings, so speed is measured on real calls, not on a lab setup. The Overview tab shows the live medians.",
     "evidence": ["First full live call: median reply 3.6 s, p90 6.9 s. The end-of-turn wait was then cut from 3.0 s to 2.0 s, and on 6 Dec to 0.4 to 1.5 s.",
                  "Speech-to-text switched to Saaras v4 at the same ~1.4 s speed but 97% key words right (was 67%).",
                  "The first voice audio dropped from ~1.75 s to ~0.75 s after moving to Bulbul v4 Flash.",
                  "Cold start (10 to 20 s on the free hosting plan) fixed by warming the agent when the page opens."],
     "gap": "Reply time is a little over 3 s, which is slower than a person. Further work is on the end-of-turn wait."},
    {"q": "How do you stop it making things up?", "status": "ready",
     "answer": "Enforced in code, not left to the prompt. Maruti facts only come from verified entries with a source link. Tool calls pass validation rules, and Maruti-specific claims are checked against what the tools returned before they are spoken. Unsupported claims are blocked.",
     "evidence": ["Three layers: verified knowledge, forced tool calls for risky questions, and a sentence-by-sentence fact check (docs/GUARDRAILS.md).",
                  "Adversarial cases 11/11. Guard cases: no invented slot, discount, booking ID or booking in any run.",
                  "Where nothing is verified, Riya says the dealer will confirm. The Overview tab counts those replies and every blocked sentence."],
     "gap": "The fact check is rule-based, so an unusual phrasing can slip past it. Flagged lines go to human review."},
    {"q": "Does it stay in the caller's language (Hindi, English, Hinglish, Marathi)?", "status": "ready",
     "answer": "The rule is to follow the caller's language each turn and never switch on its own. It is tested in every language and watched on live calls.",
     "evidence": ["Language match 40/40 on the main suite. Hindi drifting into Marathi was found in testing and fixed, and is now a regression case.",
                  "Speech-to-text keeps Hinglish as spoken (codemix mode) and the voice covers Hindi, English and Marathi.",
                  "The Overview tab estimates mismatched replies from real calls."],
     "gap": "Tamil and other languages are not supported. Tested with generated speech, not recordings of real noisy lines."},
    {"q": "Where does its car and price data come from, and how current is it?", "status": "partial",
     "answer": "From Maruti's official pages and brochures, with the source link and check date on every entry. Trim-by-trim features come from a named review site and are labelled when spoken.",
     "evidence": ["17 models covered. The Coverage table on the Overview tab shows which facts are official, which are from a review site, and which are gaps.",
                  "Prices are official starting ex-showroom prices only, with an on-road caveat and the nearest dealer."],
     "gap": "Facts were checked on a date and are not refreshed automatically. At scale they come from a managed content source with an owner and a refresh schedule."},
    {"q": "What happens when something breaks?", "status": "partial",
     "answer": "Each part has a backup, and bookings are protected against double writes and double bookings.",
     "evidence": ["Fallback chains: speech Sarvam to Deepgram, brain Sarvam to Gemini, voice Sarvam to Gemini (config.toml).",
                  "API-failure cases are in the suite. Tool errors are counted on the Overview tab. A booking is retried safely with the same ID and is never written twice.",
                  "Hard stops: 15-minute call limit and 4 tool steps per turn."],
     "gap": "The backup voice (Gemini) currently errors and is not fixed. Booking storage is a Google Sheet, so it is slow (~1 s a write) and only a demonstration."},
    {"q": "Is the caller's personal data protected?", "status": "partial",
     "answer": "The public pages show only initials and masked numbers. The full record stays in the Sheet.",
     "evidence": ["Names and phone numbers are masked on the server before any browser sees them, including inside transcripts.",
                  "Changing or cancelling a booking needs the caller's own phone number and name. A third party is refused.",
                  "The start screen carries a consent note, and call tokens are rate limited.",
                  "Asked whether data is saved, Riya answers honestly from a knowledge entry: transcripts and bookings are saved, and deletion is available on request.",
                  "Booking for a friend or family member is refused by design, and an invalid phone number is refused and asked again."],
     "gap": "No caller ID on web calls, so identity is the phone number said aloud. A production rollout needs retention rules and a data-processing agreement."},
    {"q": "How do you know a change did not break something, and how does it improve?", "status": "ready",
     "answer": "A regression gate runs before every deploy, and improvement is human-reviewed, never live self-learning.",
     "evidence": ["Gate cases run before each deploy and a failed hard check stops it. From 5 to 9 Dec it blocked 27 of 49 deploy attempts; each block was fixed in code before the next attempt.",
                  "The loop: flag a line, turn it into a test case, fix it, pass the gate, deploy (docs/IMPROVEMENT_LOOP.md).",
                  "Every deploy logs its score, shown under Test runs."],
     "gap": "Judge-based checks are noisy, which is why only the hard checks block a deploy."},
    {"q": "When does it hand over to a person?", "status": "ready",
     "answer": "Code decides. A real emergency gets safe steps, the roadside number and an immediate handover. A warning sign gets guidance first, then an offer of an inspection or a callback. Any request for a human is honoured, and a callback is only promised once a mobile number is captured.",
     "evidence": ["Triage levels: emergency, warning, question. Crash-rating, NCAP and insurance questions are not treated as emergencies (6 Dec fix from a live call).",
                  "Safety and urgent cases 7/7, and 12 new regression cases (ids start fb-) came from the 6 Dec calls. The Overview tab lists handoffs and their reasons."],
     "gap": "The handoff is logged, not routed to a live agent queue yet. That needs the contact-centre system."},
    {"q": "What does it cost per call, and how is it funded?", "status": "ready",
     "answer": "About Rs 4.9 in metered API cost for a typical 3-minute call at list prices (Rs 6.4 before the voice moved to the cheaper Flash model). Hosting and storage are on free plans and not counted. The public demo runs mostly on free tiers, with some paid credits added for testing, and automatic fallbacks.",
     "evidence": ["Rs 1.47 speech, Rs 0.42 brain, Rs 3.00 voice = Rs 4.89 (docs/BUSINESS_CASE.md). The 3-minute call and the Rs 85 per dollar rate are assumptions; the /admin Overview estimates cost from each real call.",
                  "Illustration: 60,000 handled calls a month would cost about Rs 2.9 lakh (60,000 x Rs 4.89) against about Rs 24 lakh with people (60,000 x Rs 40, an industry estimate)."],
     "gap": "The human-cost figure is an industry estimate, not Maruti's number. Telephony adds roughly Rs 0.5 to 1 a minute."},
    {"q": "Can it handle many calls at once?", "status": "gap",
     "answer": "Not load-tested. The free hosting plan allows 5 calls at once and 1,000 agent minutes a month.",
     "evidence": ["Hosting, speech, brain and voice are all services that scale by plan, so scaling is a purchasing decision more than a rebuild."],
     "gap": "No load test has been run. Before a rollout: a test at the expected peak, and a check of the Sheet's write limits, to be replaced by a database."},
    {"q": "How would Maruti roll it out, and how would you measure success?", "status": "partial",
     "answer": "In stages, behind a human fallback, with a small set of numbers watched from day one.",
     "evidence": ["Rollout plan and phone roadmap are in the PRD.",
                  "Numbers already measured on every call: containment (caller said resolved), handoff rate and reasons, bookings, reply time, language errors, blocked sentences."],
     "gap": "No pilot with real callers or a real dealer system yet. Pilot targets still need to be agreed with Maruti."},
    {"q": "What is still not covered?", "status": "gap",
     "answer": "Stated openly so nobody finds it first.",
     "evidence": ["The SMS confirmation is simulated and slots are a demonstration grid, not the dealer system.",
                  "Telephony (a real phone number) is not built. Testing used generated speech, not recordings of real callers.",
                  "On a fully booked day Riya asked for the car before checking the date; this was an open item in docs/RESULTS.md on 5 Dec."],
     "gap": ""},
]


def build() -> dict:
    return {"updated": "2026-12-10", "suites": suites(), "questions": QUESTIONS}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT)
