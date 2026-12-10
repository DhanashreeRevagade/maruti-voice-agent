# Decision log

Each entry: the choice, why, what was given up, and what changes at the scale of a real car maker's contact centre. Newest entries are at the end.

## 1. One agent with a few focused tools, not a multi-agent system
- **Why:** A handful of narrow use cases share one conversation (a caller may ask a FAQ, then book a service). One agent keeps context in one place and avoids hand-off latency and lost context between agents. Follows Sarvam's guidance on building agents: one agent, few tools, details loaded on demand.
- **Trade-off:** The system prompt grows a little with each use case (each module adds 3-4 lines).
- **At scale:** If use cases grow past ~10, group them into 2-3 specialist agents (sales, service, support) behind a router.
- **Where it stands:** 9 use cases and 20 tools, all offered on every turn. That is past "few". Live calls show the model sometimes picks a near neighbour (variant names sent to `compare_models`). Next: offer only the current use case's tools, or merge near-identical tools.

## 2. Rules enforced in code, not in the prompt
- **What:** Bookable slots, cities, models, phone format, registration format, "no confirm without a yes", max 3 bookings per call, no double booking, safety detection, call time limit (15 min), tool-step limit (4 per turn).
- **Why:** Prompts are suggestions; rules in code are enforced every time they apply. A model can be talked into "just book 9 PM", the code can't. The confirm tool refuses unless the caller has spoken after the read-back.
- **Trade-off:** Less flexible (changing the slot grid is a code change in `slots.py`).
- **At scale:** Slots come from the dealer management system (DMS) API instead of a fixed grid; the same tool contract stays.

## 3. Safety issues never get DIY advice
- **What:** Brakes, airbags, steering, warning lights, smoke, fire, leaks, accidents. Detected by keyword match (English, Hindi, romanised Hindi) on the caller's own words inside the tool, then forced to a high-priority human callback.
- **Why:** Wrong advice here can hurt someone. A false positive only costs a callback.
- **Trade-off:** Keyword lists miss unusual phrasings. The prompt also tells the model to escalate safety issues, as a second layer.
- **At scale:** Add a small classifier and log every escalation for review.

## 4. Sarvam for ears, brain and voice
- **Why:** Built for Indian languages and code-mixed speech. Saaras "codemix" mode keeps Hinglish as spoken instead of forcing one script; Bulbul has Indian customer-care voices and speaks Hindi, English and Marathi; the 105B model handles Hindi natively.
- **Speech-to-text model, measured:** the same Hinglish, Hindi and Marathi lines streamed through Sarvam: saaras:v4 (codemix) wrote 97% of the key words right (digits as 9876543210, "11:30", MH12AB1234) against 67% for saaras:v3-realtime, at the same ~1.4 s. Production uses saaras:v4 with car-name key terms. The test audio was synthetic; real-call accuracy is still to be measured.
- **Trade-off:** The free credit is small (Rs 100, roughly 30 to 60 minutes of calls), so fallbacks are needed even with some paid credits added for testing.
- **At scale:** Negotiate volume pricing; consider self-hosting the open-weights model for cost control.

## 5. Automatic fallbacks so the public link keeps working
- **What:** Each slot is a chain in `config.toml`: STT Sarvam -> Deepgram, LLM Sarvam -> Gemini, TTS Sarvam -> Gemini. LiveKit's FallbackAdapter switches when a provider errors or times out (including "out of credit"). The LLM switch is sticky. The web page shows a notice when a switch happens.
- **Trade-off:** Backup models sound and behave slightly differently.
- **At scale:** Same mechanism, used for outages instead of credit.

## 6. LiveKit Agents + LiveKit Cloud for real-time audio
- **Why:** Handles WebRTC, voice activity detection, turn-taking and barge-in (interrupting the agent) out of the box, has official Sarvam plugins, and hosts the agent on a free plan (1,000 agent minutes/month, 5 concurrent calls).
- **Trade-off:** Free plan has cold starts and a monthly minutes cap.
- **At scale:** Paid plan, or self-host LiveKit server; add telephony (SIP) so customers can call a phone number.

## 7. Google Sheets for bookings (behind a store interface)
- **Why:** Anyone with access can watch bookings arrive live; no database to keep alive (free Postgres tiers pause when idle). Uses an Apps Script web app, so no Google Cloud project or service account.
- **Trade-off:** Not a real database: slow (~1 s per write), limited concurrency (a script lock prevents double-booking).
- **At scale:** Postgres or the DMS. One new class implementing 4 methods.

## 8. Small keyword knowledge base instead of embeddings
- **Why:** 61 entries (warranty, extended warranty, Smart Maintenance Plan, service, all 17 current models, starting prices, CNG and airbags, contact), each with its source URL and fetch date, taken only from Maruti's own websites on 5 Dec 2026. On-road prices and other city or date dependent facts are excluded on purpose; where a page was silent or contradicted itself, the entry says the dealer will confirm. Keyword search is instant, free and predictable. The model translates the question to English before searching, so Hindi questions still match. If nothing matches, the tool says so and the model says "I don't know".
- **Trade-off:** Misses paraphrases with no shared words.
- **At scale:** Embeddings + a vector DB over manuals and policy docs, same `search()` contract.

## 9. Full transcripts with tool calls and latency, no analytics product
- **What:** Every call is saved to the "Call transcripts" tab: each turn, each tool call with arguments and result, and per-turn latency.
- **Why:** Reading full transcripts is the fastest way to find failures. One less account.
- **At scale:** Proper observability (LiveKit Cloud insights, an eval pipeline on sampled calls).

## 10. Idempotent bookings and graceful failure
- **What:** the booking ID is generated once when the booking is read back, and reused on every retry. A repeated "confirm" or a repeated request for the same slot and phone returns the same booking, never a second one. If the sheet fails: one silent retry (8 second timeout), then the caller is told honestly and asked if they want one more try; after a second failure a human callback is logged and the agent must not claim a booking. The Apps Script also ignores a repeated booking ID.
- **Why:** voice calls get repeated words, model retries and flaky networks. Without this, one hiccup produces two bookings or a false "confirmed".
- **Trade-off:** a second failure ends the booking attempt on the call instead of looping.
- **At scale:** use a database transaction with a unique key on (centre, slot) and an idempotency key per request.

## 11. Centre finder and urgent breakdowns
- **What:** find centres, check slots at that centre, then book (centres are simulated, two per city). A stuck-now caller ("broke down on the highway", "बीच रास्ते में") is routed to roadside help (1800-102-1800) and a high-priority human callback, not to a routine service booking.
- **Why:** separating "I need a service next week" from "I am stuck now" is the difference between helpful and tone-deaf.
- **Trade-off:** keyword detection can miss unusual phrasing; the model prompt is a second layer.
- **At scale:** real dealer locator and a small classifier for urgency, reviewed from logs.

## 12. Verified facts versus simulated data
- **What:** the page, README and agent say plainly that Maruti facts come from official pages copied on 5 Dec 2026 (every KB entry carries its URL), while centres, slots, booking IDs, SMS confirmations and callbacks are simulated. Only official starting ex-showroom prices are quoted (entry 21).
- **Why:** users must never confuse a demo booking with a real one, or a demo fact with an official one.
- **At scale:** facts from a managed content source with owners and refresh dates; bookings from the real system.

## 13. Evaluation design: hard checks plus a judge, three levels
- **What:** hard checks (tools, booking state, call counts) plus an LLM judge on every case; categories include API failures, interruptions, ambiguous requests, urgent versus routine, duplicates and adversarial. Reported as customer, agent-quality and business levels. Language match is measured in code, not by the judge.
- **Why:** one pass rate hides what matters. A bot can be fluent and still double-book, or safe and still useless.
- **Trade-off:** text mode does not exercise speech recognition or timing, and a free-tier judge is noisy, so single runs are indicative only.
- **Latest measured (5 Dec 2026, Sarvam 105B, text mode):** main set 49/59; task completion 13/20; safety and urgent 7/7; tool-call correctness 56/59; language match 40/40; adversarial 11/11. Guard set (11 cases added after the PRD review): 9/11 on two runs, with no invented slot, discount, ID or booking in either.
- **Later runs:** see [RESULTS.md](RESULTS.md) for the use-case catalogue (first run on 5 Dec: 40/50 before fixes, 49/50 on hard checks after; now 65 cases) and the latest full runs and the current regression set.
- **Next:** 25 audio clips, 3 runs per case with medians, human review of failures.

## 14. Code-forced tool calls at the moments that matter
- **What:** `agent/guards.py` decides, in code, when the model must call a specific tool this turn: a safety or stuck-car complaint forces the human callback, a short "yes" after a read-back forces `confirm_booking`, and a known troubleshooting topic (AC, won't start, mileage, Bluetooth, overheating) forces the steps tool once. At most one forced call per user turn, so it cannot loop. Callback priority is set from the caller's own words, not the model's choice.
- **Why:** the first full Sarvam 105B run (40 of 55) showed it sometimes narrates ("your booking is done") without calling the tool. A missed call at these moments is costly, so code forces the call; everything else stays free-form.
- **Trade-off:** keyword and phrase lists can misfire (a "yes" that means something else); a change word like "but" or "wait" cancels the force.
- **At scale:** replace the lists with a small intent classifier trained on logged calls.

## 15. Which Sarvam model for the brain: `sarvam-105b-conversations`
- **What:** Sarvam offers `sarvam-105b` and `sarvam-105b-conversations`. Same 55 text cases, same prompt, no code guards for tools yet: `sarvam-105b` scored 40/55 with 80% hard-check (tool) correctness; `sarvam-105b-conversations` scored 46/55 with 96% tool correctness and 100% on safety and urgent cases. The conversations model is now the default in `config.toml`.
- **Why:** tool calls are where a voice agent succeeds or fails, and the conversations variant is tuned for dialogue.
- **Trade-off:** single runs on a free-tier judge are noisy (a few points either way), so this is a clear direction, not a precise number; repeat runs are planned.
- **At scale:** re-run this comparison whenever Sarvam ships a new model; it is one line in the config.

## 15b. New car purchase flow
- **What:** a fifth use case, `agent/usecases/new_car.py`. Only four things are required (model, city, name, mobile) plus the next step: a showroom visit at a free slot in the demo schedule (simulated), or a sales callback. Fuel, transmission, budget, finance and exchange are captured only if the caller mentions them. Same read-back, yes, idempotent confirm and "simulated" labelling as other bookings. Only the official starting ex-showroom price is quoted, never on-road prices or offers.
- **Why "most efficient":** a buyer who says everything in one sentence gets a read-back immediately; the agent asks only for what is missing, two items at a time.
- **At scale:** push the lead into the dealer CRM with the preferences, and let the dealer confirm price and availability.

## 16. Echo and the self-conversation bug (found in the first live call)
- **What happened:** on laptop speakers Riya heard her own greeting through the microphone, treated it as the caller, cut herself off and "replied" to herself, which looked like repeated greetings.
- **Fix, four layers:** (1) the greeting cannot be interrupted; (2) LiveKit Cloud background voice cancellation on the caller's audio plus 3 s of interruption warm-up per reply while the browser echo canceller settles; (3) an interruption needs 0.7 s of real speech, and Riya resumes if it was only noise; (4) a code check drops any "caller" turn that arrives while Riya is speaking (or within 2 s) and is at least 70% her own recent words. Preemptive reply generation is off, trading roughly 0.2 s for stability.
- **Trade-off:** callers must speak a little longer to interrupt. Headphones still give the cleanest experience.

## 17. Call length limit
- **What:** each call stops at 15 minutes (was 10). The page warns 1 minute before and explains why when it ends.
- **Why:** protects the small free credit from a call left open. The first live call hit the old 10-minute limit without warning, which felt like a crash.

## 18. One result contract and a page that shows only what tools returned
A product review asked for the architecture itself, not the prompt, to stop invented answers.
- Every tool result starts with a code and one of six statuses (success, no_results, validation_failure,
  slot_unavailable, service_unavailable, error); the prompt says how to answer each (`usecases/results.py`).
- The same results go to the page as cards: centres, free times (with the time checked), the summary waiting
  for a yes, the confirmation with the store's reference. The page never makes up options; taps are sent to
  Riya as speech would be, so a tapped yes obeys the same read-back rule.
- The slot is re-checked right before saving; a failed or timed-out save is followed by a status check
  (`Store.booking_status`) before any retry, so a slow sheet can never cause a double booking.
- Knowledge entries carry category, models, type (official, third-party, demo), verified date and status;
  expired (over 365 days), unapproved and instruction-like entries are skipped at load.
- Consent note on the start screen, phone numbers masked in transcripts, rate limit on call tokens.
- Not done, on purpose: Postgres/Supabase and FastAPI (the Sheet store and in-agent tools already enforce the
  same rules, and moving is one file), developer diagnostics view, embeddings, real human transfer.

## 19. Continuous improvement: a human-reviewed loop, not self-learning
- **What:** calls are logged with tool results and latency (numbers masked); testers flag bad replies on the page;
  `evals/calls_to_cases.py` turns flags into draft eval cases; reviewed cases are tagged `regression`; every
  deploy is gated on the unit tests plus the regression cases' hard checks. Weekly review checklist in
  `docs/IMPROVEMENT_LOOP.md`.
- **Why not let the agent learn live:** one caller could teach it a wrong price or a rule bypass, and changes
  would be untraceable. Every change is a reviewed edit to code, knowledge, prompt or settings, tied to a test.
- **Trade-off:** slower to improve than automatic learning, and the gate costs a few Sarvam credits per deploy.

## 20. Language follows the caller; Marathi; SMS-style confirmation; phone calls later

- **Language:** Riya never switches on her own. She keeps the caller's language and switches only on a
  clear switch (3+ words) or an explicit ask. Short replies like a place name never switch. The TTS
  language code is set each turn so the voice matches the reply. Why: in the first call she drifted
  to English with an English-accented voice, which felt broken to a Hindi speaker.
- **Marathi:** Sarvam's STT, LLM and Bulbul TTS all list Marathi (mr-IN). Added; text-tested only.
- **Confirmation:** say "confirmed, details by SMS", don't read the reference. Real SMS needs a paid
  DLT-registered sender in India, so the SMS is simulated, shown on screen and logged.
- **Phone calls (roadmap, not built):** LiveKit SIP can bridge a phone number to the same agent with
  no agent changes. Needs a SIP trunk and an Indian number from a provider (paid per minute and per
  month), compliance with Indian telecom rules for business calling, and a recording consent line
  at the start of the call. Not in scope for now.

## 21. Starting prices yes, on-road prices no; official sources only

Product decision: callers expect a ballpark, so Riya gives the official starting ex-showroom price
(dated) and always adds that the on-road price depends on city and variant, then offers the
nearest dealer. On-road prices, offers, discounts, EMIs and waiting periods change by city, dealer
and date, so they are never quoted. Every car fact must come from Maruti's own websites; anything
only found on third-party sites was removed rather than kept with a warning. In code: the knowledge
base search returns a model's price entry only together with the "dealer confirms" entry, and
offer or discount questions only get the dealer entry.

## 22. Changing and cancelling bookings

Callers need to move or cancel what they booked. Riya finds a booking by the caller's own mobile
number and name, never by reference (references are not read aloud, so callers don't have them).
Reschedule, change of car or problem, and cancel all use the same read-back and yes rule as a new
booking. Rows are never deleted: the old row is marked Cancelled or "Rescheduled to <new id>", so
the sheet keeps the full history and the slot frees up. Guards in code: a caller who says the
booking is someone else's is refused, at most 2 different numbers can be looked up per call, a
number different from the one booked with in the same call is refused, and the store itself
rejects a change when the phone does not match. Limit: on the web there is no caller ID, so
anyone who knows a number and name could find that booking. On a real phone line the caller ID
(or an OTP by SMS) would be the check.

## 23. Ending a call gracefully, and asking if it was resolved

After a request is done Riya asks "anything else?", then "was your query resolved today?", logs
the answer (yes, no, partly, not answered) with the call transcript, says goodbye and closes the
call. The call can't be ended while a booking or change is waiting for a yes, and it closes only
after the goodbye has been spoken (with a 20 s safety net). The share of "yes" answers is a simple
self-reported resolution rate to track alongside task completion.

## 24. A separate English voice

The English voice sounded heavy. Eight Sarvam voices read the same three English lines
(`evals/tts_voices.py`, samples at `/voices/` on the live site):

| Voice | First audio | Key words heard back |
|---|---|---|
| Bulbul v3, priya (old) | 1.7 s | 89% |
| Bulbul v3, ishita | 1.29 s | 94% |
| Bulbul v4 Flash, simran_en_customer (new default) | 0.76 s | 100% |
| Bulbul v4 Flash, ishita_en_customer | 0.77 s | 100% |
| Bulbul v4 Flash, neha / shalini / simran (other styles) | 0.75 to 0.88 s | 89 to 94% |

English replies now use Bulbul v4 Flash with an English customer-care voice; Hindi and Marathi keep
Bulbul v3 priya. The voice is switched per reply language (`sarvam_tts_voices` in `config.toml`).
v4 Flash is also cheaper (Rs 2 per 1,000 characters vs Rs 3). Smoothness is a matter of ear, so
the samples page lets anyone compare and pick; changing the voice is one line. The Gemini backup
voice failed in this test (an API format error) and needs fixing before it can be relied on.

## 25. A fact check on Maruti-specific claims, in code

A test call showed the prompt alone is not enough: Riya called diesel "unsafe", merged two prices
into "about 6 lakh" and guessed an electrical fault. Product decision: Riya may state a fact,
safety claim, opinion or number only if a verified source returned it in this call; otherwise she
says she doesn't have verified information and offers the dealer. Verified safety facts (airbags,
NCAP ratings) are still answered. Enforced in `agent/claims.py` (sentence-level check before the
voice) and `agent/guards.py` (product questions force a knowledge search). Cost: about one sentence
of buffering before speech. Full description: `docs/GUARDRAILS.md`.

## 26. One voice: Simran in every language

| Voice | Hindi key words | Marathi key words | First audio |
|---|---|---|---|
| Bulbul v3 priya (old) | 82% | 78% | ~1.75 s |
| Bulbul v4 Flash simran_enhi_customer (new) | 82% | 89% | ~0.74 s |

English uses simran_en_customer (100%, 0.76 s). Samples at `/voices/` on the live site.

## 27. General car knowledge is allowed; Maruti facts stay verified-only

A test call showed the strict rule from decision 25 made Riya unhelpful: she refused to explain
what Smart Hybrid or 5-star BNCAP means, asked for the caller's priorities and then could not use
them, and could not list the models. Product decision: questions about general car knowledge (what
ADAS, ABS, airbags, NCAP ratings, hybrid, CNG, AMT or ground clearance are) may be answered from
the model's general knowledge, simply and without naming a Maruti model. Anything about Maruti or
one of its cars (models, features, safety ratings, prices, seats, ground clearance, suitability)
still needs a verified knowledge base entry. Recommendations are made with facts (models within a
budget, 7-seaters, the two models whose official pages state 210 mm ground clearance), never with
Riya's own ranking. Unsafe or dangerous verdicts still need a verified source in every case.
To support this the knowledge base gained official line-up, SUV, budget, seating and rough-road
entries and 10 short general explainers, labelled "General car knowledge, not Maruti specific" on
the page. Enforced in `agent/claims.py` (rules apply to Maruti-specific sentences only). Full
description: `docs/GUARDRAILS.md`.

## 28. Slot lookups survive a slow bookings sheet

In the same call the first slot check worked but the next two failed, so Riya could not book 11 AM.
The bookings sheet (Google Apps Script) sometimes takes several seconds to answer. Now the sheet is
woken with one cheap read at the start of each call, every lookup is tried twice, and if both
tries are slow Riya reuses this call's answer for the same centre and date from the last 10
minutes. Double-booking is still impossible because the sheet re-checks the slot when saving.
If the sheet is down for longer, Riya apologises and offers to try again or a human callback.

## 29. Wake the agent when the page opens

On LiveKit Cloud's free plan the agent sleeps between calls and a cold start adds 10-20 s before it
joins. Paying for an always-on plan is out of budget. Instead the page pings `/api/token?warm=1`
when it opens; the server creates a "warm-" room, which makes LiveKit boot the agent, and the agent
leaves it after a second (no speech, no model calls, no transcript). Limits: one ping per 30 s per
server instance and 3 per visitor per 10 minutes, so it costs at most a few seconds of agent time
per visit. A visitor who taps Start within a second of opening the page may still wait.

## 30. Facts retrieved are always spoken, briefly

**Problem.** A caller saw model facts in the side panel but heard "I don't have verified information".
**Decision.** Three layers: (1) the guard treats related wording as grounding (litre/hybrid grounds
"engine"); (2) if a sentence is blocked while a card is on screen, Riya says the verified details are
on the screen and asks which part to explain; (3) if the reply after a retrieval is empty, the short
brief is spoken. The spoken brief is built in code from verified facts (`brief()` in
`usecases/model_info.py`), not by the model, so it cannot drift.
**How to change.** Wording in `agent/claims.py` (ON_SCREEN), facts in `agent/knowledge/model_details.py`.

## 31. Variant comparisons only from stated variant facts

**Decision.** `agent/knowledge/variants.py` lists every variant with fuel, gearbox, ex-showroom price
and the features Maruti's price page shows for it (all 17 models, 6 Dec 2026; the e VITARA page has
names only). Aloud, Riya gives a short summary: how many variants, the price span, why prices step
up (automatic and CNG premiums measured from these prices), and what the top variants add. She never
reads the list; the full table is on screen. Anything the page does not show is "not stated, the
dealer will confirm". Riya never ranks cars or variants. To update, edit the rows from the price page.

## 32. Recommendations match stated needs to facts, never Riya's opinion

**Decision.** Riya recommends only by matching what the caller said (budget, seats, fuel, gearbox, use)
to verified facts (`suggest_models`). Results are ordered by a stated rule (closest to budget, or
highest ground clearance for rough roads), not by preference, and she never calls a car the best.
Fuel advice is general knowledge and labelled as such. Arena vs NEXA uses Maruti's own positioning.

## 33. Safety is triaged, not treated as one alarm

Live calls showed the first rule was too blunt: any mention of brakes or a crash rating pulled Riya
into an emergency hand-off. Now troubleshooting returns a `safety_level`: emergency, warning,
question or none. Crash-rating, NCAP, insurance and past-accident questions are questions. A warning
(spongy brakes, a warning light) gets guidance and an offer of an inspection booking or a callback.
Only an emergency gets safe steps, the roadside number and an immediate hand-off, and Riya does not
ask "anything else?" after it. Trade-off: the model decides the level, so a wrong level is possible;
the emergency words stay in code as a floor. At scale: a small classifier reviewed from logged calls.

## 34. A callback is promised only with a number

`transfer_to_human` answers NEED_PHONE when no number was captured (unless the caller declined), and
code forces the hand-off once they give one. Before this, Riya said a person would call and had no
number to call. At scale: the same rule, with the number taken from caller ID on a phone line.

## 35. The caller picks the centre, and the number must be valid

Riya never chooses a centre for the caller: a centre the caller named is used as said, otherwise she
offers the list. The model often left the field empty even when the caller had named one, so code
fills it from what the caller said. A phone number that is too short, too long or all zeros is
refused and asked again; an old number is never silently reused. A pending booking is dropped when
the caller switches between a service and a test drive, and the confirmation names what was booked
(root cause of one wrong "service confirmed": the model never called the service tool and a "yes"
confirmed an old test drive). Lesson: every new strict tool rule makes the weaker model flakier, so
re-run the evals that omit the field the rule now requires.

## 36. Pickup and drop is built; booking for someone else is not

Riya books pickup and drop as part of a service visit (address captured, the workshop confirms).
Booking on behalf of a friend or family member stays refused, by decision on 6 Dec: it is too risky to build, because
a wrong booking in someone else's name is worse than asking them to call. Changing or cancelling needs the caller's own phone and name.

## 37. Privacy answers are honest

Asked "is my data saved?", Riya answers from a knowledge entry: call transcripts and booking details
are saved, and deletion is available on request. A pronunciation layer (`agent/speech.py`) fixes car
names and digit read-backs in the voice step only, so what is logged stays as written.

## 38. Median with p90 beside it, and where the speed work goes

Reply time is shown as the median, with the 90th percentile next to it. A few slow turns (a booking
check that waits on the sheet, a noisy line) would drag an average up and hide how a normal turn feels;
the median is the typical turn, and p90 shows the slow ones that callers remember. The target is
median under 1.5 s. Measured over 340 replies in 21 test calls: median 3.13 s, p90 5.86 s (the pilot gate is 2.5 s, see PILOT_PLAN.md). About 1.5 s is waiting for the
speech service to finalise the caller's words, 0.7 s is the brain's first word and 0.35 s is the voice.
Cut first: the speech-service silence setting (low risk). Kept off: early reply generation (it would
run tools on unfinished sentences). Next candidates, each to be measured on its own: a short spoken
acknowledgement while a tool runs, a smaller prompt, and a quicker start (greeting takes 3.4 to 3.9 s).

**Update.** Live now: speech-service end-of-speech silence 600 ms with fast streaming; endpointing 0.4 to 1.5 s unchanged; early reply generation still off. Before: median 3.17 s, p90 6.04 s (47 calls). After: expected about 2.4 s, **to be measured** from real calls on /admin. Not claimed until measured.

## 39. Compare accepts what callers actually say

Callers compare variants ("top manual of the Swift with the top manual of the Baleno"), not only models.
The compare tool splits the model name from the variant text and uses the variant comparison, so the
caller gets the answer once, without an apology first. Wrong arguments now produce a question back, not a refusal.

## 40. Stored data is English-letter, transcripts stay verbatim

Everything that goes into the database is written in Latin letters so it can be searched, filtered and
joined whatever language the caller spoke. Free text is asked for in English (the model translates); names and
addresses are transliterated by rule in code, because translating a name would change it. The transcript keeps
the exact words in `text` and adds `text_en`, so the record stays accurate and is still searchable in English.
Cost: a rule-based spelling can differ slightly from the caller's own. Swap: change `latinise` or the translate step.

## How to swap each piece

| Piece | Where | How to swap |
|---|---|---|
| Speech-to-text | `agent/config.toml` `[models] stt` | Reorder the list. New vendor: one function in `agent/providers/registry.py`. |
| LLM (brain) | `[models] llm` | Same. Model name in `[models.options]`. |
| Text-to-speech / voice | `[models] tts` | Same. Voice per language in `sarvam_tts_voices` ("model/speaker"). |
| Database | `[store] backend` | Write a class with the methods in `agent/stores/base.py`, register in `get_store()`. |
| Knowledge base | `[knowledge]` + `agent/knowledge/maruti_faq.md` | Edit the markdown to change answers. New search method: one class with `search()`. |
| Use cases | `[usecases] enabled` | Add `agent/usecases/<name>.py` with NAME, INSTRUCTIONS, TOOLS. Remove from the list to switch off. |
| Limits | `[limits]` | Tool steps per turn, max call length, timeouts. |
| Slots, cities, centres, models | `agent/usecases/slots.py` | Lists at the top of the file. |

## 41. The reply language changes slowly, by code

One message is weak evidence: speech labels slip and short clauses carry shared words. The language is set from the caller's first message, changes at once only on an explicit request or a long message, and otherwise needs the same new language twice in a row. Text in another Indian script is mapped to Devanagari instead of being rejected, so Riya never tells a Hindi caller to "speak Hindi". Trade-off: a caller who genuinely switches mid-call with a very short sentence waits one extra message for the switch.

## 42. Live-call round 2: IST per turn, time of day, phones, never the same dead end, urgent help first
- **Date and time:** injected as a system note on every turn in India time (a worker lives for days). Slots 9:30 AM to 6:30 PM, every 30 minutes, seven days including Sundays; same-day slots only while at least 60 minutes ahead. Morning = 9:30-11:30, afternoon = 12:00-3:30, evening = 4:00-6:30 (night counts as evening). The caller's own day words override the model's date.
- **Phones:** one tolerant parser (spaces, dashes, commas, +91/0, Devanagari digits, spoken digit words). Read back digit by digit in two groups.
- **Safety and handover always route.** Burning smell, smoke, brakes, will not start and "someone who can help" force the safety tool or the handoff regardless of history (re-armed every 3 turns). A blocked reply is never the same fallback twice: the second time she asks for the mobile number for a callback.
- **Urgent need first:** roadside assistance and same-day options lead; no "nearer centre" claim without the caller's area.
- **Reverses decision 21 in part:** a rough on-road range is now allowed for a named model, built in code from the official starting price (about 12 to 20 percent above ex-showroom), spoken as approximate, dealer confirms the exact figure. Offers, discounts, EMIs and waiting periods are still never quoted.
- **Booking reference:** she says confirmed, details by SMS and on screen, and offers once to read the reference.
