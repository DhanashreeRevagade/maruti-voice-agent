# Changelog

Every change to Riya, newest first, with the reason. Mistakes found in calls are listed in the
call audit (linked from the README) and each one becomes a regression test in `evals/cases.json`
(`"regression": true`). No deploy goes live unless those tests pass (see `IMPROVEMENT_LOOP.md`).

## 10 Dec 2026 - docs match the code: real test counts, full runs, slot hours
- The README and docs still quoted 169 main cases, 87 gate cases, a 50-case catalogue and 116 to 133 unit tests from 7 Dec. The repository has 200 main cases, 102 gate cases, 65 catalogue cases (the original 50 plus 15 live-feedback cases) and 198 unit tests. All docs now say so.
- New `scripts/doc_counts.py` reads those counts from the files and fails the new "Docs counts check" workflow on any pull request whose docs disagree, so they cannot drift again. `web/kb/evidence.json` is regenerated and checked the same way.
- Full runs of every case on 10 Dec: main 194/200 on hard checks (189/200 with the judge), all 102 gate cases pass; catalogue 61/65 (59/65). Five failures were out-of-date expectations (instant hand-off before the number; hand-off for a cancellation Riya now does herself), updated and re-run green. Five are real and listed as open in RESULTS.md.
- The knowledge base told callers slots run "9:30 AM to 5:30 PM, Monday to Saturday", and four validation messages said "to 5:30 PM". The schedule has been 9:30 AM to 6:30 PM on all seven days since 7 Dec. Fixed, with `tests/test_slot_hours_text.py` so the wording follows `slots.py`.

## 8 Dec 2026 - a clear "no" when a car does not have a feature
- Her spoken test: "Does the Fronx have a sunroof?" and "Does the Swift have ADAS?" got "not stated, the dealer can confirm". Neither car has them.
- Re-read all 17 official brochures. Where a brochure has a full variant-wise feature table and no variant lists the feature, the fact is now "not offered" and Riya says a plain no: sunroof on Swift, Fronx, Baleno, Celerio, Jimny, XL6; ADAS on Swift, Fronx, Celerio, Dzire, Grand Vitara, Jimny, XL6. Brochures read only as images (S-Presso, Eeco, Brezza, Ertiga, Invicto) and Alto K10 / Wagon R stay "not stated".
- A test checks that no "not offered" fact contradicts the official variant lists or the labelled trim lists.

## 8 Dec 2026 - a plain "yes" no longer picks an option for the caller
- Her live test: Riya asked for a test drive date, she said "yes", and Riya took the first date. Asked "test drive or showroom visit?", "yes" became the test drive.
- Fix in code: when the caller only says yes/ok and Riya's last question needed a choice or a detail (either/or, date, time, city, name), no tool runs that turn and Riya asks which one. Yes to a single yes/no offer or to a booking read-back still works as before.
- Test conversations (evals) now pass every caller turn through the same filter as live calls.

## 8 Dec 2026 - "yeah" no longer turns into "Brezza"
- Live call 12:17 PM IST: Riya asked for the city, the caller said "yeah", and speech-to-text returned "Brezza. Yeah." Brezza had never been mentioned. Car names are boosted as key terms in speech-to-text, so a short or unclear sound can come back as a car name. The same call had "Brezza" appear four more times and a lone "However," five times.
- Her follow-up: unclear words in general turn into car names. Rule now: a car name that was not clearly said and was not already in the call is confirmed ("did you mean ...?") before Riya uses it, also when it would change the car mid-call. Clear requests are used as said.
- Fix in code: a short caller turn that is only an unmentioned car name plus yes/ok words, while Riya's last question was not about the car, is answered as the yes/ok. A lone unmentioned car name makes Riya ask "did you mean the ...?" before switching cars. A lone "However," is treated as noise. Real car names (asked for, already in the call, or in a real sentence) are untouched.

## 8 Dec 2026 - /data page shows again
- Cause: one missing ")" in the calls table script of web/data.html (added with the 8 Dec /data speed fix). The browser refused the whole page script, so the page stayed empty while the data feed itself was healthy (HTTP 200, 59 calls, about 4.5 s fresh, 0.3 s cached). No rows needed to be removed.
- Fix: the line is rewritten plainly. New check web/pages.test.mjs compiles every inline page script; it runs with the Python tests and in a new "Web pages check" workflow on every pull request that touches web/.

## 8 Dec 2026 - Riya no longer answers her own voice or the room

In a live call, speech recognition turned single sounds ("Yes.", "Ah.", "Un.") into caller turns and Riya
answered each one, so the call carried on without the person. Causes: the echo check ignored anything under
3 words, it compared only with Riya's finished replies (not the sentence she was speaking), and its window
(2 s after she stops) was shorter than the speech-to-text delay plus the end-of-turn wait. Now noise-only
words are never answered, a bare "yes"/"ok" heard while she talks without having asked anything is dropped,
one-word sounds cannot interrupt her, and the echo check uses the sentence being spoken with a 4 s window.
Also: "sir or madam" is removed before speaking, and a booking request that already names the centre, date
and time always checks slots first (the deploy gate case that blocked the 7 Dec fixes). New Actions workflow
"Recent calls" prints the newest calls from the masked feed with a self-talk flag per call.

/data and /admin keep the last good copy in the browser and show it, with its time, when the Sheet read is
slow or fails (instead of an error); the edge cache may also serve the last good copy for up to a day on errors.

## 7 Dec 2026 (evening) - live-call feedback round 2: why the same problems came back

Root causes (each now has a permanent regression test, see `docs/RULES_NOT_TO_REGRESS.md`):
- **Stuck on one line.** (1) "AC smells like burning" was not a safety phrase (only the exact words "burning smell" were), so no safety advice was forced; (2) the claim guard compared Devanagari digits with Latin digits, so any reply repeating the caller's number was blocked as "no verified information", and the same fallback repeated; (3) safety forcing ran once per call. Now: wider burning-smell patterns in three languages, forcing re-arms after 3 turns, "someone who can help" counts as a handover request, and a blocked reply is never the same fallback twice in a row (second time she asks for the mobile number for a callback).
- **Time of day and dates.** "Afternoon" was reported on 6 Dec but was never built or listed as open. The prompt also carried the date from when the worker started, so a long-running worker went stale. Now the date, time and bookable dates (India time) are injected every turn, the grid is 9:30 AM to 6:30 PM every 30 minutes on all seven days including Sundays, "this weekend" is the coming Saturday, and morning/afternoon/evening/night filter the slots offered. Today is bookable while slots remain (at least 60 minutes ahead).
- **Phone numbers.** The parser accepts 10 digits with any spaces, dashes, commas, +91 or 0, Devanagari digits, spoken digit words and double/triple. A phone followed by a comma was not read digit by digit in speech; fixed. Read back as "9 8 2 0 1, 4 5 6 7 8".
- **Urgent help first**: when the car will not start or the need is urgent (hospital), roadside assistance and same-day options come first; no centre is called "nearer" without knowing where the caller lives (enforced in the claim guard too).
- **Gender:** a caller said Riya always treated them as female. The prompt already said not to, but the model still slipped, so a code step (`claims.neutral_caller`) now rewrites feminine verbs aimed at the caller ("आप चाहती हैं" to "आप चाहते हैं") and drops "madam" before anything is spoken; her own feminine forms are untouched.
- Smaller: squeaky brakes get calm advice and are not repeated after "I use it daily"; "hi" gets an English greeting; a rough, labelled on-road range is given (DECISIONS 42); Sunday test drives; after a booking she offers once to read the booking reference.

## 7 Dec 2026 - steadier reply language, no "speak one of three languages" prompt

- **What went wrong (found in a real call):** the speech service sometimes writes a Hindi or Marathi caller's words in another Indian script (Gurmukhi, Bengali ...). Riya treated that as an unsupported language and asked the caller to speak Hindi, English or Marathi. Separately, the reply language was re-decided from each single message, so one English clause or a romanised Marathi sentence flipped the whole reply.
- **Fix:** other Indian scripts are converted letter-for-letter to Devanagari (`agent/scripts.py`) and treated as the current language. The reply language now changes only on an explicit request, on the caller's first message, on a long message (8+ words), or when the same new language appears in two messages in a row (`language.decide`). More Marathi markers added. Riya never asks the caller to pick a language because of a script slip; if she cannot follow, she asks them to repeat.
- **Not the cause:** the 0.6 s end-of-speech setting from earlier today. Broken-up transcripts happened at the same rate before it. Start-up time (about 3.8 s) is unchanged by today's work.
- **Also:** an English reply that contains any Hindi letters is replaced by the standard English "no verified information" line, so a mixed sentence is never spoken (the model slipped one past the gate).
- **Tests:** 6 new unit tests (script remap, first-message switch, one stray clause, two messages switch, romanised Marathi, explicit ask).

## 7 Dec 2026, 8:19 AM IST - everything stored in English letters

- **Why:** names, addresses and notes in Hindi or Marathi make later database queries and reports hard.
- **Names, pickup addresses and every free-text note** are written in Latin letters at the store boundary
  (`agent/translit.py`, `latinise` in `agent/stores/base.py`): पियुष becomes Piyush. The tools also ask the model
  to write reasons and notes in English. Read-backs during the call still use the caller's own script.
- **Call transcripts** keep the caller's words verbatim in `text`; turns that are not plain English also get
  `text_en`, translated once when the call ends. If that step fails the transcript is still saved.
- **Limits:** a transliterated name is a rule-based spelling, not a translation; the original words stay only in the transcript.
- Deployed after the gate passed. Earlier the same morning: speed settings and the comparison fix (8:00 AM IST).

## 7 Dec 2026 - speed and fixes from four live calls

Found by reading the four calls logged on 7 Dec. Each fix has a test; the first three also have gate cases.
- **Comparison apologised, then compared anyway (3 times in one call).** Cause: the model passed variant
  names ("Swift ZXi+ MT", "Baleno Alpha (O) MT") to `compare_models`, which only knows models. The tool
  returned "need two different current models", Riya said sorry, and then answered from earlier results.
  Fix: `compare_models` now splits "model + variant", hands variants to `compare_variants` (same model or
  across two models), and its failure text no longer reads as a refusal. Cases `fb2-compare-*`.
- **A sentence was blocked by mistake.** "Better to check with a workshop" (advice) was treated as ranking
  a car, so the caller heard a cut-off stub, then the fallback 12 s later. The check now ignores
  "better to check / confirm / ask" in English, Hindi and Marathi, and still blocks "the Baleno is better".
- **Helpline number** is spoken as digits in every language (it was read as English words in a Hindi reply).
- **Empty duplicate log rows.** A job that never spoke (a second join of the same room around a deploy)
  logged an empty call, which inflated the call count. Calls with no turns are no longer saved.
- **Speed.** The speech service now finalises a turn after 600 ms of silence (`sarvam_stt_silence_ms`);
  before it waited about 1.4 s, so the end-of-turn timer always ran to its 1.5 s limit. Expected saving 0.6 to 0.8 s per reply.
  Not changed, on purpose: early reply generation (`preemptive_generation`) stays off, because a reply
  started on half a sentence would trigger tools and guards on words the caller did not finish.
- **Dashboard note.** The "reply time" bar added speech-to-text and end-of-turn wait, but both start when the
  caller stops speaking and overlap. The true wait is the median reply time, not the sum of the bars.

## 6 Dec 2026, 11:55 PM IST - fixes from live-call feedback

Deployed after the gate passed 85/85 (an earlier attempt failed on model slips that were fixed or re-run).
- **Safety triage.** `safety_level` is emergency, warning, question or none. Crash-rating, NCAP,
  insurance and past-accident questions are not emergencies. A warning (spongy brakes, a warning
  light) gets an answer plus an offer of an inspection booking or callback, with no instant human.
  An emergency gets safe steps and the roadside number, asks for a mobile, and does not ask "anything else".
- **Hand-off needs a number.** `transfer_to_human` answers NEED_PHONE without one, unless the caller
  declined; code forces the hand-off once they give it.
- **Centre never chosen for the caller.** A centre the caller said is used (even when the model leaves
  the field blank); otherwise Riya asks (NEED_CENTRE).
- **Phone validation.** An invalid run of digits blocks the booking until a valid number is given.
- **No stale pending booking.** Switching between service and test drive drops the old one, and the
  confirmation names what was booked. Root cause of a wrong "service confirmed": the model never called
  the service tool and a "yes" confirmed an old test drive.
- **Pickup and drop** is booked by Riya as part of a service visit. **Friend or family booking stays
  refused** (decision 6 Dec: too risky to build).
- **Pronunciation** (`agent/speech.py`): hyphenated words, Fronx, digits with "and".
- **Knowledge:** the standard warranty entry now wins for "Swift ka warranty"; new entries for privacy
  (honest: transcripts and bookings are saved), True Value, Alto 800 and Super Carry; pickup is now official.
- **Page:** a message typed during the greeting is held until it ends; the type box is always visible
  (a fixed bar on phones); clearer microphone-blocked wording.
- **Next step forced:** after a free slot the caller asked for and a known number, the next call is the
  prepare tool.
- Lesson: a new strict tool rule makes the weak model flaky; always re-run the evals that omit the
  now-required field.
- Still open: language stickiness on mixed Hindi and Marathi, multi-part questions, some model facts that
  need an official-page scrape, Pune centre data, Dzire pronunciation.

## 6 Dec 2026, late night - dashboard Tests tab, Indian times, UI polish

- **/admin has a second tab, "Tests and evidence".** It lists the questions a deployment review is
  likely to ask (accuracy, speed, made-up answers, languages, data sources, failures, personal data,
  change control, handoff, cost, scale, rollout, what is not covered) with the evidence for each and
  an honest "gap" line. It shows the two test suites by area (counted from `evals/`), the latest
  logged runs and the measured results. Data comes from `web/kb/evidence.json`, rebuilt with
  `python -m scripts.export_evidence`.
- **Times show in Indian time** ("6 Dec 2026, 7:45 pm") on /admin and /data. The Sheet sends UTC;
  the pages used to print it raw, and "today" and the per-day chart could be off by a day.
- **Look and feel:** one shared style for /admin, /data and the call page (sticky header, softer
  cards, clearer tabs, focus outlines, two-column help tiles on phones). Behaviour is unchanged.

## 6 Dec 2026, night - variants and prices for every model

- All 17 models now have their full variant list from Maruti's price pages (name, fuel, gearbox,
  ex-showroom price, features shown). Riya says it in two or three sentences, for example "15
  variants from Rs 5.84 lakh to Rs 8.96 lakh; automatic costs about Rs 45,000 more, CNG about
  Rs 90,000 more; the top variants add automatic AC and LED projector headlamps", and shows the
  table on screen. Comparing two variants (or base and top) gives the price gap and what it brings.
- Variant and comparison questions go straight to these tools, not a general search.
- **Advisor.** "Which car should I buy?" makes Riya ask about budget and use first (at most two
  questions). Then `suggest_models` finds 2 or 3 models that match the stated needs (budget, seats,
  fuel, automatic, body type, rough roads) from the price pages and model facts, and Riya names the
  fact that matches each need, never "the best". General fuel advice (EV for short city runs charged
  at home, hybrids in traffic, CNG where pumps are near) comes from general knowledge, labelled as
  such, then links to the Maruti models with that fuel. Arena vs NEXA is explained from Maruti's own
  NEXA launch release: two networks with different models, NEXA the premium retail format.

## 6 Dec 2026, evening - a spoken brief for every model, comparisons, retrieved facts always spoken

From callers who said "there is no information on every model" and one who saw the facts in the
side panel but never heard them:
- **Why it was not spoken.** The claim guard blocked a sentence about the "engine" because the
  source said "2.0 litre strong hybrid" (not the word engine), and the replacement said "I don't
  have verified information" while the panel showed the facts. Fixes: related wording now grounds
  a term; when a card is already on screen and a sentence is blocked, Riya says the verified
  details are on the screen and asks which part to explain; if the model says nothing after a
  retrieval, the short brief is spoken. Tests cover all three.
- **Spoken brief.** Asking about any of the 17 models gives: body type, showroom (Arena or NEXA),
  seating, price range, fuel options, colour count and highlight features, then a menu (interior,
  safety, engine, colours, variants, comparison, test drive; availability, waiting period and
  discounts go to the dealer). Detail groups (`agent/knowledge/model_details.py`) fill the panel.
- **Comparisons.** Model against model (price range, engine, highlights added), and variant
  against variant (`compare_variants`) using only variant facts Maruti states (Swift brochure and
  model pages); anything else is "not stated, the dealer will confirm", never invented.
- **Spare parts** answer (service centre or dealer, no stock claims) and a demo rule that every
  demo centre offers every model.

## 6 Dec 2026, afternoon - slots that keep working, model facts, general car knowledge, faster start

From a full test call (English, Hindi, Marathi) where Riya was not helpful enough:
- **Slots not found.** The first check for Park Street, Kolkata worked; the next two (for 11 AM)
  failed because the bookings sheet did not answer in time. Now the sheet is woken at call start,
  each lookup is tried twice, and this call's recent answer is reused if the sheet is slow.
- **A phone number blocked as a "price".** The fact check read the caller's 10-digit number as an
  unverified price and replaced Riya's sentence. Numbers the caller gave are now recognised.
- **Mileage treated as a breakdown.** "Road conditions, budget and mileage" (buying priorities)
  started the low-mileage troubleshooting steps. Troubleshooting now needs a complaint ("mileage
  has dropped").
- **No model information.** Riya could not list the models or answer "which SUVs", "under 6 lakh",
  "7 seats" or "bad roads". Added official entries for the full line-up by type, SUVs, starting
  prices from lowest to highest, 7-seaters, and the two models whose pages state 210 mm ground
  clearance with 4x4.
- **General questions refused.** "Smart Hybrid मतलब क्या?" and "5 star BNCAP म्हणजे काय?" were
  refused. General car knowledge is now allowed (decision 27) and 10 short explainers were added
  (ADAS, ABS/EBD/ESP, airbags, NCAP, hybrids, CNG, gearboxes, ground clearance and 4x4, mileage and
  range, ex-showroom vs on-road). Maruti-specific claims still need a verified source, and new
  recommendation phrases are caught ("good option", "suitable", "handles roads well"), which
  Riya used in this call without a source.
- **Slow first hello (15-20 s).** LiveKit's free plan puts the agent server to sleep when no call is
  running; waking it takes 10-20 s (LiveKit's own figure). Riya's own set-up after joining takes
  about 2-3 s. Now the page sends a wake-up ping as soon as it opens (and when the visitor returns
  to the tab), so the server boots while the visitor reads the page; the agent leaves that tiny
  "warm-" room after a second. If joining still takes over 5 s, the page says Riya is waking up.
  Each call now logs its start-up timings (role `startup` in the transcript), and the "Startup
  latency" workflow measures cold and warm join times.
- **"What models do you offer?"** was read as a question about offers and discounts. Fixed.
- **Tests.** 8 new conversation tests (general knowledge on both sides, line-up, budget, bad roads,
  mileage as a priority) and 6 new unit tests.

## 6 Dec 2026, late morning - cleaner page, more polite Riya

- **Page.** Removed the language and demo labels from the header, the model panel, the Flag
  buttons and the three fact boxes, so a customer sees only Riya, the call button, the
  conversation and what Riya checked. Messages are shorter and kinder ("Sorry, we could not
  connect" instead of error wording). One footer says honestly that bookings, slots and SMS
  are a demonstration. Testing tools (model panel, per-turn latency, Flag buttons) are still
  there: add `?review` to the page address.
- **Results panel kept and improved.** Renamed "What Riya checked", keeps the last 6 results
  instead of 4, and each knowledge-base answer links to the official Maruti page it came from.
- **Politeness.** Warmer greeting ("आज मैं आपकी क्या मदद कर सकती हूँ?"), courtesy rules per
  language (आप / जी / कृपया in Hindi, तुम्ही / कृपया / धन्यवाद in Marathi, please / thank you in
  English), one short apology when something fails or she must ask again, polite refusals,
  a thank-you after every booking or change, and the "no verified information" and time-up
  lines now start with an apology. Replies stay 1-2 sentences.
- **Tests.** 5 new tone tests (angry caller, thanks after booking, polite refusal, respectful
  Marathi, unclear speech); 3 added to the deploy gate. All 5 pass, and the booking and
  change tests still pass (12/12).

## 6 Dec 2026, morning - guardrails against made-up answers, caller-led language, Simran voice, faster replies

From a full test call (Hindi then Marathi) that went wrong in several places:
- **Made-up claims.** Riya said diesel engines are "unsafe and a theft risk" (a phrase from her
  instructions about bypassing locks, applied to the wrong question), rounded two prices into
  "about 6 lakh", and guessed an electrical fault. Now every sentence is checked in code against
  this call's tool results before it is spoken; safety verdicts, opinions, product facts and
  numbers that are not in a verified result are replaced by "I don't have verified information,
  the dealer can confirm" (see `docs/GUARDRAILS.md`). Product questions force a knowledge search.
- **Knowledge base:** fuel types and diesel checked on all 17 official model pages (no current
  model lists diesel), variant names added for all 17 models, prices cross-checked on the model
  and price pages (80 entries).
- **Language.** Riya switched from Marathi to Hindi after one-word answers ("हो", "हां") and on
  Marathi lines with few marker words. Detection now counts Marathi-only and Hindi-only words, and
  short or shared words never change the language. Tested on the real call lines.
- **Voice.** Simran (Bulbul v4 Flash) is now used for Hindi and Marathi too, not only English
  (before, the call was Hindi/Marathi so the old voice was used throughout). First audio about
  0.75 s instead of 1.75 s in the voice test.
- **Speed.** Sarvam speech-to-text "fast" profile, shorter end-of-turn wait (0.4 to 1.5 s, was 0.6 to
  2.0 s, and 2.0 s was hit on most turns), and no separate "Thinking" step on screen.
- Tests: 8 new unit tests (55), 12 new conversation cases (112, 45 gating).

## 6 Dec 2026 - microphone on phones

- Start now asks for the microphone first, directly from the tap, so phones show the permission
  popup (before, the request came after connecting, and some phones never showed it).
- If the microphone is blocked, the page shows steps for that exact browser (Android Chrome,
  Samsung Internet, iPhone Safari, Chrome on iPhone, Firefox, desktop) with Try again / Reload.
- Inside WhatsApp, Instagram or Facebook (which block the microphone) the page says so on load
  and shows how to open it in Chrome or Safari, with a Copy link button.
- If the phone blocks sound until a tap, a "Tap here to hear Riya" button appears.

## 5 Dec 2026, late night - change or cancel bookings, graceful ending, smoother English voice

- **Change or cancel a booking.** Callers can move a booking to another day, time or centre, change
  the car or the problem description, or cancel it. Found by their own mobile number and name; read
  back once; applied only after a yes. Old rows are marked Cancelled or Rescheduled, never deleted.
  Requests to change someone else's booking are refused in code.
- **Graceful ending.** After a request: "anything else?", then "was your query resolved today?".
  The answer is saved with the call (new "Issue resolved" and "Ended by" columns), then Riya says
  goodbye and ends the call herself instead of leaving it hanging.
- **English voice.** English replies now use Bulbul v4 Flash (simran_en_customer): first audio in
  0.76 s instead of 1.7 s and every key word heard back correctly. Hindi and Marathi unchanged.
  Samples of all voices tested: `/voices/` on the live site.
- **Sheet script updated** (`docs/sheets_apps_script.js`): status columns and find / cancel /
  reschedule / update actions. Must be re-deployed in the sheet for changes to work.
- Tests: 9 new unit tests (46 total), 7 new eval cases (100 total, 37 gating).

## 5 Dec 2026, night - car facts re-verified on official sites, all models, starting prices

Every car fact was re-checked against Maruti's own pages only (marutisuzuki.com, nexaexperience.com,
marutisuzukicommercial.com) on 5 Dec 2026. What changed:
- Removed (not on any official page): the free service schedule (1,000 km / 5,000 km / 10,000 km),
  the 10,000 km service interval and the Rs 2,500 to 7,500 service cost (all from a third-party
  site); Grand Vitara mileage, boot space, ground clearance, colours and CNG; Baleno "1.2 litre"
  and ABS claim; demo guesses on service time, pick-up and payment methods. Riya now says the
  workshop or owner's manual confirms these.
- Corrected: Arena and NEXA line-ups (Victoris added; Ignis and Ciaz are no longer listed);
  Baleno now lists its ADAS features; CNG and 6-airbag lists match each model page.
- Added: all 17 current passenger models (S-Presso, Celerio, Eeco, Victoris, XL6, Jimny, Invicto,
  e VITARA were missing) for facts and test drives, plus Maruti Suzuki Commercial (Super Carry, Tour H1).
- Prices: Riya may give the official starting ex-showroom price per model, with the date checked,
  and must add that the on-road price depends on city, variant, taxes and insurance, and offer the
  nearest dealer. Never on-road prices, variant prices, offers, discounts, EMIs or waiting periods.
  Baleno has no price on its official page, so Riya says the dealer will share it.
- 7 new regression cases (prices in English and Hinglish, Baleno no-price, Victoris, e VITARA,
  Jimny in Hindi, Invicto test drive) and 2 unit tests (every model has facts and a price entry;
  no third-party entries).

## 5 Dec 2026, evening - 50-case use-case catalogue and speech-to-text upgrade

- New 50-case suite (`evals/catalogue.json`) built from a catalogue of real use cases: test drive,
  service, troubleshooting, FAQ, voice and multilingual (Hinglish, Marathi, self-corrections, digits
  spoken as words), failure and security (availability down vs fully booked, sheet outage, double
  confirm, prompt injection, data requests). Each case records input, expected intent, entities,
  tool, the actual tools and reply, pass or fail and an error category.
- First run on the real Sarvam 105B brain: 40/50. Real failures fixed in code and prompt:
  Hindi replies drifting into Marathi; fault description overriding an explicit service booking;
  "Shall I book it?" before the read-back on self-corrected or spoken-digit requests; asking for
  details before a human hand-off; bare refusal of an unsafe bypass request; slow availability check.
  Four of them are now regression cases that gate every deploy (26 in total).
- Speech-to-text experiment (`evals/stt_modes.py`, `evals/stt_stream.py`): the same Hinglish,
  Hindi and Marathi lines through Sarvam's modes and models. saaras:v4 codemix wrote 97% of key
  words right (digits as 9876543210, times as 11:30, MH12AB1234) vs 67% for saaras:v3-realtime,
  at the same ~1.4 s. Production switched to saaras:v4 with car-name key terms. Caveat: synthetic
  (clean) audio, so real-call accuracy still needs measuring.

## 5 Dec 2026, evening - second round of feedback on the first live call

Language
- Riya never switches language on her own. She continues in the caller's language and switches only
  when the caller clearly switches (3+ words in another language) or asks ("English please").
  This replaces the earlier rule that kept Hindi sticky.
- The voice is told the reply language every turn (hi-IN, en-IN or mr-IN), so a Hindi reply is
  never spoken with the English voice settings. This was the "bad English accent".
- Marathi added (Sarvam supports Marathi in speech-to-text, the LLM and Bulbul voice). Tested in
  text evals only, not yet on a real Marathi call.

Conversation hygiene
- Greeting cut to one short line.
- After a booking Riya says it is confirmed and the details are sent by SMS. She does not read the
  booking reference aloud unless asked. The SMS is simulated: shown on the booking card, logged in
  the transcript, clearly labelled.
- Name, mobile, car and city are remembered for the whole call; the mobile is never asked twice.
- Details are read back once, in one short sentence, with the mobile in two groups of five digits.

Data and page
- 16 cities with simulated centres; slots every 30 minutes from 9:30 AM to 5:30 PM.
- Sales callbacks store "Callback - requested HH:MM" in the Time column (was "callback NC-xxxx",
  which looked like a wrong time).
- While you speak, the page shows "Listening..." instead of the live speech-to-text guess, which
  was often wrong English for Hindi. Your final words appear when you finish.
- The agent waits for your page to join before sending the panel info (Ear / Brain / Voice), which
  was sometimes lost at the start of a new call.
- Microphone: the page checks what the browser already allows and says so. The browser, not the
  site, remembers the permission; choosing "Allow this time" makes it ask again next visit.

Tests: 5 new regression evals (language stays English, follows a switch, Marathi reply, no
reference read aloud, no phone re-ask) and 2 unit tests. 22 regression cases now gate deploys.

## 5 Dec 2026, afternoon - fixes from the first full live call (call-usillyfl)

Found in the call audit (12 mistakes, 11 fixed):
- Name saved as "Dhanshari": names are now kept exactly as said (Devanagari allowed), never re-spelled.
- Asked for name and mobile again for the second booking: details reused within the call.
- One-word answers ("Andheri") flipped Hindi to English.
- Read out long slot lists: at most 3 times aloud; the earliest alone when asked.
- Said a model was "most popular" without a source: ranking claims banned.
- Only one test drive per call was allowed: now several.
- Service: a described fault means repair / inspection (no need to ask the type); registration
  optional; fake state codes rejected.
- Sales callback checked time slots and saved "null" in details: callbacks have no slot; empty
  values cleaned before saving.
- Booking ID repeated if the caller interrupts it; end-of-turn wait cut from 3.0 s to 2.0 s.
- Added 7 regression evals from the call and 5 unit tests, plus the deploy gate.
- The gate then blocked the deploy: Riya asked "Shall I book it?" before reading the details back,
  so the caller had to say yes twice. Fixed in the prompt, gate passed, deployed.
