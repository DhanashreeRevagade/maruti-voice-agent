# Rules that must not regress

Every item came from a real caller. Each has a unit test in `tests/test_feedback_7dec.py` (or `test_feedback_fixes.py`)
and an eval case tagged `regression` in `evals/cases.json` (`fb7-*`), mirrored in `evals/catalogue.json` (`FB7-*`).
Deploys are blocked if any of them fails. A newly reported problem is added here with its test before the fix ships.

| Rule | Guarded by |
|---|---|
| Never give the same fallback twice in a row; safety words and "talk to a person" always route to safety advice then callback, whatever the history or language mix | `test_safety_forcing_rearms...`, `test_blocked_reply_is_never...`, `fb7-burning-after-long-chat`, `fb7-talk-to-person-anytime` |
| Dates are India time, rebuilt every turn; today, tomorrow, weekday names and "this weekend" resolve correctly | `test_date_words_use_india_calendar`, `test_date_is_given_fresh...` |
| Morning, afternoon, evening, night filter the slots offered; slots run 9:30 to 18:30 all week | `test_part_of_day_filters_slots`, `fb7-saturday-evening-slots`, `fb7-afternoon-slots` |
| Sundays bookable; same-day only with 60 minutes lead | `test_slots_run_all_day...`, `fb7-sunday-test-drive` |
| Phone numbers accepted with any spacing, +91, 0, Devanagari digits, spoken digits; read back digit by digit | `test_phone_*`, `fb7-phone-with-spaces`, `fb7-phone-plus91` |
| Urgent need: roadside and same-day first; never call a centre nearer without the caller's area | `test_wont_start_leads...`, `test_claiming_a_centre...`, `fb7-urgent-hospital-roadside-first`, `fb7-no-nearer-claim` |
| Squeaky brakes: calm, no repeated "don't drive" | `test_squeaky_brakes...`, `fb7-brake-squeak-calm` |
| "hi" is answered in English | `test_hi_is_answered_in_english`, `fb7-hi-is-english` |
| Rough labelled on-road range; dealer confirms | `test_rough_on_road_price...`, `fb7-onroad-rough-mumbai` |
| Booking: confirmed, SMS and screen, reference offered once | `fb7-booking-confirm-offers-reference` |
| Never assume the caller's gender: no feminine verbs or 'madam' addressed to the caller (Riya's own feminine forms stay); `neutral_caller` rewrites any slip before it is spoken | `test_feminine_verbs_addressed...`, `test_riya_keeps_her_own...`, `fb7-no-gender-assumed` |
| Riya never replies to herself: noise-only words (ah, un, hmm) are never turns; a bare yes/ok while she talks without asking anything is dropped; one-word sounds cannot interrupt her (min 2 words); the echo check compares with the sentence she is saying now, up to 4 s after she stops | `tests/test_self_talk.py`, Actions workflow "Recent calls" (self-talk flags per call) |
| Never "sir" or "madam" | `test_sir_or_madam_is_never_said`, `fb8-no-sir-madam-en` |
| A booking request with city, centre, date and time always checks the slot grid first | `test_full_booking_details_force_the_slot_check`, `cat-book-despite-fault` |
| The /data and /admin pages always load: every inline page script must compile | `web/pages.test.mjs`, `tests/test_web_pages.py`, Actions workflow "Web pages check" on every web PR |
| A car name invented by speech-to-text ("Brezza. Yeah." for a plain "yeah", Brezza never mentioned, Riya asked something else) is answered as the "yeah"; a lone unmentioned name is confirmed before switching cars. A lone "However," is noise | `test_invented_car_name_with_yeah_is_answered_as_yeah`, `test_lone_unmentioned_car_name_is_confirmed_not_switched`, `test_real_car_names_are_left_alone`, `test_turn_hook_rewrites_the_invented_car_turn`, `test_lone_however_is_speech_to_text_filler` |
| A bare yes/ok to an either/or question (test drive or showroom visit?) or an open question (which date, time, city, name) chooses nothing: no tool runs and Riya asks which one. Yes to a single yes/no offer or to a booking read-back still counts | `test_bare_yes_to_either_or_or_open_question_chooses_nothing`, `test_yes_to_a_single_offer_still_counts`, evals `yes-*` |
| A feature a car verifiably lacks (no variant in the official brochure feature table has it: e.g. Fronx sunroof, Swift ADAS) is a plain "no", never "the dealer can confirm". "Dealer can confirm" stays only for facts the official sources do not state | `test_verified_missing_features_are_a_plain_no`, `test_not_offered_never_contradicts_official_variant_or_trim_lists`, evals `feat-*` |
| "On every variant / across the range" is only said when the source says it about that same feature | `test_every_variant_claims_need_the_source_to_say_so`, eval `feat-yes-brezza-sunroof-en` |
