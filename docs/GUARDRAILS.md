# Guardrails: how Riya is kept accurate and safe

Riya runs on a language model, and a language model will sometimes say things that sound right but
are not. So the rules that matter are enforced in code, not left to the prompt. The prompt tells
Riya the rules; the code checks that they are kept, and blocks or forces an action when they are not.

## The three layers

| Layer | What it does | Where |
|---|---|---|
| 1. Verified knowledge for Maruti facts | Every fact about Maruti and its cars comes from one file of entries copied from Maruti's official websites, each with its source URL and the date it was checked. One exception: what each trim adds over the one below (LXi to ZXi+) comes from trusted review sites (Autocar India, CarDekho, ZigWheels and similar), always labelled "as listed by <site>, not by Maruti", and Maruti's own figure wins on any conflict (`agent/knowledge/trims.py`). General car knowledge (what ADAS or a 5-star rating means) may come from the model, and the file also has short general explainers marked "General car knowledge". | `agent/knowledge/maruti_faq.md` |
| 2. Forced actions | For some messages, code decides which tool Riya must call this turn, so she cannot answer from memory. | `agent/guards.py` |
| 3. Fact check before speaking | Sentences with Maruti-specific claims, safety verdicts, opinions or numbers are checked against what her tools returned in this call. A sentence that fails the check is not spoken. | `agent/claims.py` |

## Layer 2: forced actions (`agent/guards.py`)

| When the caller... | Code forces |
|---|---|
| describes an emergency (smoke, brakes failing, stuck on the road) | safe steps and the roadside number, then a high-priority hand-off. Riya asks for a mobile first and does not say "anything else?" afterwards |
| describes a warning sign (spongy brakes, a warning light) | guidance first, then an offer of an inspection booking or a callback, not an instant human |
| asks about crash ratings, NCAP, insurance or a past accident | nothing forced: these are questions, not emergencies, and are answered from verified entries |
| gives a phone number that is too short, too long or all zeros | the booking is refused until a valid number is given (an old number is never reused silently) |
| names a centre | that centre is used as said; with none named, Riya offers the list and never picks one |
| asks for a human or a person | a hand-off to a human, straight away, once a mobile number is captured (the tool answers NEED_PHONE without one, unless the caller declined) |
| says yes to a booking read-back | the booking confirmation tool (so a "yes" is never ignored) |
| says yes to a change or cancellation read-back | the change confirmation tool |
| describes a known car problem (AC, won't start, low mileage, Bluetooth, overheating) | the approved self-check steps. Mileage counts only as a complaint ("mileage has dropped"), not as a buying priority ("budget and mileage matter") |
| asks about a car fact: fuel (diesel, petrol, CNG, hybrid, electric), mileage, variants, features, airbags, ADAS, ABS, safety ratings, seats, SUVs, budget, the model line-up, warranty, price, or "which is better/best" | a knowledge base search before answering |

## Two kinds of questions

| Kind | Example | Where the answer comes from |
|---|---|---|
| About Maruti or one of its cars | "Does the Ertiga have ADAS?", "Which Maruti SUVs are there?", "Is the Brezza safe?", "What is the Swift's price?" | Only a verified knowledge base entry from Maruti's official websites. If there is none: "I don't have verified information on that, the dealer can confirm." |
| General car knowledge, not about one company | "What is ADAS?", "What does 5-star BNCAP mean?", "What is a Smart Hybrid?", "AMT or automatic?" | Riya may explain from general knowledge, simply, without naming a Maruti model. The knowledge base also has short explainers for the common ones. |

Helping someone choose is done with facts, not opinions. If the caller says "bad roads, budget,
mileage matter", Riya searches the knowledge base and shares what is verified: the models within
the budget (official starting prices), the 7-seaters, or that the Grand Vitara and Jimny pages state
210 mm ground clearance and offer 4x4. She never says "X is best for you" on her own.

## Layer 3: the fact check (`agent/claims.py`)

Riya's reply is checked one sentence at a time, before it reaches the voice. The facts a sentence
may use are: the results of the tools called in this call (knowledge base answers, centres, free
slots, booking results), plus, for numbers only, what the caller said and the system date list.

A sentence is **Maruti-specific** if it names a model, Maruti, Arena or NEXA, or says "our cars" /
"हमारी cars" / "आमच्या", or says "it / इसमें / यात" right after a model was named. The product-fact,
"safe" and opinion rules apply only to Maruti-specific sentences, so a general explanation passes.
Unsafe or dangerous verdicts and numbers are checked in every sentence.

| Rule | Applies to | Spoken only if | Example blocked |
|---|---|---|---|
| Product facts | Maruti-specific sentences | the term (diesel, CNG, hybrid, electric, turbo, automatic, 4x4, sunroof, ADAS, airbags, NCAP, mileage, warranty, engine) appears in a knowledge base result of this call | "The Ertiga has ADAS" before the knowledge base was searched |
| "Safe" claims | Maruti-specific sentences | a verified rating (airbags, NCAP) is in a tool result | "The Brezza is very safe" with nothing looked up |
| "Unsafe / dangerous" claims | every sentence | a safety check result of this call says so | "Diesel engines are not safe", "it is not safe to fix this yourself" |
| Opinions and recommendations | Maruti-specific sentences | the same word appears in a verified entry. Covers best, better, most popular, recommend, good option, suitable, ideal, "handles roads well", and Hindi and Marathi forms | "The Swift is the best car for you", "e VITARA एक अच्छा option है, जो rough roads के लिए suitable है" |
| Prices | every sentence | the amount matches an official starting price within 1% (lakh or rupees). A mobile number the caller gave is not a price | "Swift and Brezza start at about 6 lakh" (official: 5.84 and 7.55 lakh) |
| Other numbers | every sentence | mileage, km, years, %, litres, ratings and large numbers match a verified number or the caller's own words | "It gives 30 km per litre" |

Allowed, for example: "ADAS uses cameras and radar to help the driver brake in time", "Smart Hybrid
एक petrol engine technology है जो बेहतर efficiency देती है", "5 stars is the highest crash test rating".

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
- Slot lookups: the bookings sheet is woken at the start of every call, each lookup is tried twice, and if the sheet is still slow Riya reuses this call's answer for the same centre and date from the last 10 minutes. The sheet itself refuses a slot that was taken in the meantime, so this cannot double-book.
- Bookings can be changed only with the caller's own mobile number and name; requests for someone else's booking are refused.
- Prices: only official starting ex-showroom prices; offer, discount and EMI questions only get the "dealer confirms" entry.
- Text in knowledge entries is treated as data: entries that look like instructions are skipped.
- Phone numbers are masked in call logs.

## How the guardrails are tested

- Unit tests (`tests/`, run on every deploy): the fact check, forced actions, language detection on
  real call lines, booking rules.
- Conversation tests (`evals/cases.json`), with tricky ones: "is diesel safe", "which car is best",
  "is Baleno better than Swift", rounded prices, Marathi and Hindi staying put through one-word
  answers, and real language switches. Also the other side: "what is ADAS", "Smart Hybrid मतलब
  क्या", "5 star BNCAP म्हणजे काय" must be explained, and "which car for bad roads", "what cars do
  you have" and "cars under 6 lakh" must be answered with official facts, not refused. Cases tagged `regression` must pass before any deploy.
- Real calls: every call transcript is saved with blocked sentences marked, for review.

## Added 7 Dec (evening)
- A blocked reply is never the same fallback twice in a row; safety words and handover requests are always routed (see `docs/RULES_NOT_TO_REGRESS.md`).
- No claim that a centre is "nearer" unless the caller said where they live.
- Digits the caller said in Devanagari count as grounded when Riya reads them back.
