# Business case: cost per call

Estimate for a typical 3-minute support call (about 12 back-and-forth turns) on the all-Sarvam stack,
using list prices checked on 5 Dec 2026. Prices exclude GST. USD converted at Rs 85.

## Per call

| Part | Usage per call | List price | Cost |
|---|---|---|---|
| Speech-to-text (Sarvam Saaras v4, streaming) | 3 min of open mic | Rs 0.49 / min | Rs 1.47 |
| LLM (Sarvam 105B) | ~40K input tokens (most of it the repeated prompt, cacheable), ~800 output | Rs 10 / 1M in, Rs 25 / 1M out | Rs 0.42 |
| Text-to-speech (Bulbul v4 Flash) | ~1,500 characters | Rs 2 / 1K chars | Rs 3.00 |
| Agent hosting (LiveKit Cloud, Ship/Scale overage) | 3 agent minutes | $0.01 / min | Rs 2.55 |
| **Total** | | | **about Rs 7.44 per call (Rs 2.50 per minute)** |

All languages now use Bulbul v4 Flash (Rs 2 / 1K chars, since 6 Dec): the voice costs Rs 3.00 instead of Rs 4.50 and a typical 3-minute call comes to about Rs 7.44 (1.47 + 0.42 + 3.00 + 2.55). With the earlier Bulbul v3 voice (Rs 4.50) a call was about Rs 9. The /admin page estimates the same way from each call's length and the characters Riya spoke.
Voice output is the biggest cost, so short replies (which also feel faster) save money directly.

## Assumptions

A 3-minute call of about 12 turns, list prices before GST, Rs 85 to the dollar, about 1,500 characters
spoken, about 40K input tokens (mostly the repeated prompt) and about 800 output tokens, three agent minutes
of hosting. Real calls differ: the dashboard estimates each call from its own length and characters spoken
(about Rs 10.58 on the test calls so far, which were longer).

## Cost per resolved query (the better measure)

Cost per call hides failures. Divide total cost by the calls where the caller's request was completed or
correctly handed to a person (a resolved query), and compare that with the human cost per resolved call.
The only resolution figure so far is 3 yes of 4 answers, which would give about Rs 9.9 per resolved query
(7.44 / 0.75). That sample is too small to rely on. The pilot measures it properly (PILOT_PLAN.md).

## Against a human agent

A typical Indian contact-centre call costs in the range of Rs 30 to Rs 60 once salary, seats, training and
supervision are included (industry estimate, not Maruti's number). The agent does not replace people for
complaints or safety issues; it takes the repetitive volume (bookings, FAQs, simple checks) and passes the
rest to humans with the reason and phone number already captured.

**Illustration:** if 1 lakh calls a month are bookings and FAQs, and the agent fully handles 60% of them:
- 60,000 calls x Rs 7.44 = about Rs 4.5 lakh a month for the agent
- versus 60,000 x Rs 40 = Rs 24 lakh a month for humans
- roughly Rs 19.5 lakh a month saved, plus 24x7 availability and zero hold time.
- The 60% is an assumption, not a measurement. The pilot (PILOT_PLAN.md) exists to measure it.

## What changes at scale
- Volume pricing with Sarvam and prompt caching cut the LLM and speech costs further.
- Telephony (a real phone number through SIP) adds roughly Rs 0.5 to 1 per minute.
- Measure containment (calls finished without a human) and booking conversion; those decide the real ROI.

## Demo funding
The project started on free tiers. Sarvam's free credit (Rs 100) covers roughly 30 to 40 minutes of calls, and some paid credits were added for testing. If a provider's credit runs out, the demo switches automatically to Gemini and Deepgram free tiers, so the public link keeps working.
