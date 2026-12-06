# Guardrails: how Riya is kept accurate and safe

Riya runs on a language model, and a language model will sometimes say things that sound right but
are not. So the rules that matter are enforced in code, not left to the prompt. The prompt tells
Riya the rules; the code checks that they are kept, and blocks or forces an action when they are not.

## The three layers

| Layer | What it does | Where |
|---|---|---|
| 1. Verified knowledge only | Every car fact comes from one file of entries copied from Maruti's official websites, each with its source URL and the date it was checked. Nothing from third-party sites. | `agent/knowledge/maruti_faq.md` |
| 2. Forced actions | For some messages, code decides which tool Riya must call this turn, so she cannot answer from memory. | `agent/guards.py` |
| 3. Fact check before speaking | Every sentence Riya is about to say is checked against what her tools returned in this call. A sentence that fails is never spoken. | `agent/claims.py` |

## Layer 2: forced actions (`agent/guards.py`)

| When the caller... | Code forces |
|---|---|
| describes a safety problem (brakes, smoke, airbag light, steering) or is stuck on the road | a hand-off to a human, high priority, with the roadside number |
| asks for a human or a person | a hand-off to a human, straight away |
| says yes to a booking read-back | the booking confirmation tool (so a "yes" is never ignored) |
| says yes to a change or cancellation read-back | the change confirmation tool |
| describes a known car problem (AC, won't start, mileage, Bluetooth, overheating) | the approved self-check steps |
| asks about a car fact: fuel (diesel, petrol, CNG, hybrid, electric), mileage, variants, features, airbags, safety, warranty, price, or "which is better/best" | a knowledge base search before answering |

## Layer 3: the fact check (`agent/claims.py`)

Riya's reply is checked one sentence at a time, before it reaches the voice. The facts a sentence
may use are: the results of the tools called in this call (knowledge base answers, centres, free
slots, booking results), plus, for numbers only, what the caller said and the system date list.

| Rule | Spoken only if | Example blocked |
|---|---|---|
| Product facts | the term (diesel, CNG, hybrid, electric, turbo, automatic, 4x4, sunroof, ADAS, airbags, NCAP, mileage, warranty, engine) appears in a knowledge base result of this call | "Maruti has no diesel" before the knowledge base was searched |
| Safety claims | a tool result of this call says the same kind of thing: a verified rating (airbags, NCAP) for "safe", or a safety check result for "unsafe / stop driving" | "Diesel is unsafe and a theft risk", "it is not safe to fix this yourself" |
| Opinions and rankings | the same word ("best", "better", "most popular") appears in a verified entry | "The Swift is the best car for you", "Baleno is better than Swift" |
| Prices | the amount matches an official starting price within 1% (lakh or rupees) | "Swift and Brezza start at about 6 lakh" (official: 5.84 and 7.55 lakh) |
| Other numbers | mileage, km, years, %, litres, ratings and large numbers match a verified number or the caller's own words | "It gives 30 km per litre" |

Questions to the caller ("Petrol or CNG?") are not claims, so the product-fact and opinion rules
skip them. Safety and number rules still apply.

**When a sentence fails,** it is replaced, once per reply, by "I don't have verified information on
that. Our dealer can confirm it for you." in the caller's language (Hindi, Marathi or English), and
the blocked sentence with the reason is written to the call transcript (role `guard`) so it can be
reviewed and, if needed, turned into a test.

**What it cannot catch:** numbers said as words ("छह लाख"), and wrong claims that use no
checked term (for example a wrong opening time for a showroom). The prompt rule and the tests below
cover those; transcripts are reviewed for anything new.

## Language (`agent/language.py`)

Rule: Riya replies in the language the caller is speaking and changes only when the caller does.
- Each caller message is classified as Hindi, Marathi, English or unclear. Hindi and Marathi share
  the Devanagari script, so code counts words that belong to only one of them ("आहे", "नाही",
  "पाहिजे" are Marathi; "है", "नहीं", "चाहिए" are Hindi). Romanised Hindi (Hinglish) is spotted the same way.
- Short or shared words ("हो", "हां", "ok", "yes", names, places) never change the language.
- The reply language goes to the model as an instruction every turn, and the voice is switched to match.

## Other rules enforced in code

- No booking or change without the caller's yes after a read-back; no duplicate bookings; the slot is re-checked before saving.
- Bookings can be changed only with the caller's own mobile number and name; requests for someone else's booking are refused.
- Prices: only official starting ex-showroom prices; offer, discount and EMI questions only get the "dealer confirms" entry.
- Text in knowledge entries is treated as data: entries that look like instructions are skipped.
- Phone numbers are masked in call logs.

## How the guardrails are tested

- Unit tests (`tests/`, run on every deploy): the fact check, forced actions, language detection on
  real call lines, booking rules.
- Conversation tests (`evals/cases.json`), with tricky ones: "is diesel safe", "which car is best",
  "is Baleno better than Swift", rounded prices, Marathi and Hindi staying put through one-word
  answers, and real language switches. Cases tagged `regression` must pass before any deploy.
- Real calls: every call transcript is saved with blocked sentences marked, for review.
