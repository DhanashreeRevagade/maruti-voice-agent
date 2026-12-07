"""Claim guard, product-question guard and caller-led language (no API keys needed)."""
from agent.claims import Grounding, check, split_ready
from agent.guards import forced_tool
from agent.knowledge.base import get_knowledge_base
from agent.language import detect, next_lang
from agent.usecases.base import CallState
from agent.stores.json_file import JsonFileStore

KB = get_knowledge_base("keyword", "maruti_faq.md")


def grounding_for(question, user=""):
    text = "\n".join(e.question + "\n" + e.answer for e in KB.search(question))
    return Grounding(text, "Bookable dates 2026-12-07. Roadside 1800-102-1800.", user)


def test_diesel_answer_needs_the_knowledge_base_and_never_a_safety_verdict():
    nothing = Grounding("", "", "मुझे diesel car चाहिए")
    assert check("माफ़ कीजिए, Maruti Suzuki की cars में diesel option नहीं मिलता।", nothing)
    g = grounding_for("does Maruti sell diesel cars")
    assert check("No current Maruti model lists a diesel engine on the official website.", g) is None
    for bad in ["यह unsafe है और theft का risk भी रहता है।", "Diesel engines are not safe.", "डीज़ल गाड़ी खतरनाक होती है।"]:
        assert check(bad, g) == "unverified safety claim", bad


def test_safety_claims_allowed_only_when_verified():
    g = grounding_for("tell me about the Dzire")  # official: 6 airbags, 5-star Global NCAP
    assert check("The Dzire has 6 airbags and a 5-star Global NCAP rating.", g) is None
    assert check("The Dzire is unsafe on highways.", g) == "unverified safety claim"
    safety_tool = Grounding("SAFETY (status: success). This can be unsafe. Stop driving if safe and call roadside.", "", "")
    assert check("Please stop driving, it can be unsafe.", safety_tool) is None


def test_opinions_and_rankings_blocked_unless_a_source_says_so():
    g = grounding_for("tell me about the Swift")
    assert check("The Swift is the best car for you.", g)
    assert check("Baleno, Swift से बेहतर है।", g)
    assert check("Which time works better for you?", g) is None
    assert check("Which car would you like, petrol or CNG?", g) is None


def test_prices_and_numbers_must_match_verified_values():
    g = grounding_for("starting price of the Swift")
    assert check("The Swift starts from Rs 5,83,900 ex-showroom.", g) is None
    assert check("Swift starts from about 5.84 lakh ex-showroom.", g) is None
    assert check("Swift और Brezza लगभग 6 lakh से शुरू होती है।", g)
    m = grounding_for("Swift mileage")
    assert check("It gives 24.8 km per litre.", m) is None
    assert check("It gives 30 km per litre.", m)
    user = Grounding("", "", "my number is 9822233344, MH17PK3730")
    assert check("Your mobile is 98222 33344.", user) is None


def test_sentences_split_without_breaking_prices():
    ready, rest = split_ready("Price is Rs. 5,83,900 ex-showroom. Shall I book? Yes")
    assert ready == ["Price is Rs. 5,83,900 ex-showroom. ", "Shall I book? "] and rest == "Yes"
    assert split_ready("It is 5.84 lakh")[0] == []


def test_product_questions_force_a_knowledge_search(tmp_path):
    s = CallState(call_id="t", store=JsonFileStore(str(tmp_path / "s.json")), kb=KB)
    s.user_turns = 1
    assert forced_tool(s, "मुझे diesel car चाहिए") == "search_faq"
    s.user_turns = 2
    assert forced_tool(s, "which one is better, Swift or Baleno?") == "search_faq"
    s.user_turns = 3
    assert forced_tool(s, "book a Swift test drive in Pune tomorrow") is None


def test_knowledge_base_has_fuel_and_variant_facts_for_every_model():
    from agent.usecases import slots

    assert "diesel" in KB.search("does the Swift have diesel")[0].answer.lower()
    for m in slots.TEST_DRIVE_MODELS:
        assert any(e.question == f"What variants does the {m} come in?" for e in KB.entries), m


def test_language_follows_the_caller_only():
    convo = [  # Dhannu's call: Hindi, then Marathi with short answers in between
        ("मुझे new car लेनी है।", "hi"), ("पुणे में।", "hi"),
        ("नाही तुला काहीच कळत नाही. Information बरोबर पाहिजे.", "mr"),
        ("Earliest slot जो पण असेल त्यात booking करून टाका माझी.", "mr"),
        ("ठीक आहे.", "mr"), ("हो.", "mr"), ("नेम. धन्नू.", "mr"), ("नाही, Thank you.", "mr"), ("हां.", "mr"),
        ("मुझे हिंदी में बात करनी है", "hi"), ("ok", "hi"),
        ("Can we talk in English please, I want a test drive", "en"), ("haan", "en"), ("Kothrud", "en"),
        ("Mujhe kal test drive book karni hai", "hi"),
    ]
    cur, streak = "hi", 0
    for text, want in convo:
        cur, streak = next_lang(cur, streak, text)
        assert cur == want, (text, cur)
    for short in ["हो", "हां", "ok", "yes", "Pune", "धन्यवाद"]:
        assert detect(short) is None, short


def test_greeting_and_fallbacks_are_polite():
    from agent.claims import FALLBACK
    from agent.main import GREETING, TIME_UP
    assert "नमस्ते" in GREETING and "आप" in GREETING
    assert FALLBACK["hi"].startswith("माफ़ कीजिए") and FALLBACK["en"].startswith("Sorry")
    assert FALLBACK["mr"].startswith("क्षमस्व")
    for lang, text in TIME_UP.items():
        assert any(w in text for w in ("धन्यवाद", "Thank you")), lang
    for lang, text in FALLBACK.items():  # the fallback must still pass the claim check itself
        from agent.claims import Grounding, check
        assert check(text, Grounding("", "", "")) is None, lang


def test_general_car_knowledge_is_allowed_but_maruti_claims_still_need_sources():
    nothing = Grounding("", "", "Smart Hybrid मतलब क्या?", last_user="Smart Hybrid मतलब क्या?")
    # generic explanations: allowed from general knowledge
    for ok in ["Smart Hybrid एक petrol engine technology है जो बेहतर efficiency देती है।",
               "ADAS uses cameras and radar to help you brake in time.",
               "Airbags cushion you in a crash and work with the seat belt.",
               "I can help you with a showroom visit to discuss road conditions, budget and mileage."]:
        assert check(ok, nothing) is None, ok
    # Maruti-specific claims without a source: blocked
    for bad in ["The Ertiga has a sunroof.", "हमारी cars में ADAS मिलता है।",
                "e VITARA एक अच्छा option है, जो rough road conditions के लिए suitable है।",
                "For bad roads I'd suggest the Grand Vitara or Brezza, which handle varied roads well.",
                "The Swift is the best car for you."]:
        assert check(bad, nothing), bad
    # "it" right after the caller named a model counts as that model
    g = Grounding("", "", "Ertiga के बारे में बताइए", last_user="Ertiga के बारे में बताइए")
    assert check("It has a sunroof.", g)
    # a generic scary verdict is still never allowed
    assert check("Diesel engines are not safe.", nothing) == "unverified safety claim"


def test_phone_number_is_not_mistaken_for_a_price():
    g = Grounding("", "", "my number is 7350312208")
    assert check("क्या मैं यही number, 7350312208, पर call arrange कर दूँ?", g) is None
    assert check("Shall I call you on 98765 43210?", Grounding("", "", "9876543210")) is None
    assert check("Shall I call you on 98765 43210?", Grounding("", "", ""))  # a number nobody gave


def test_lineup_budget_and_glossary_questions_find_entries():
    def qs(q):
        return " | ".join(e.question for e in KB.search(q))
    assert "What cars does Maruti Suzuki sell" in qs("What cars do you have")
    assert "SUVs" in qs("Which SUV options are there")
    assert "budget" in qs("cars under 6 lakh")
    assert "bad roads" in qs("Which car is best for bad roads")
    assert "ADAS" in qs("What is ADAS")
    assert "Smart Hybrid" in qs("What is Smart Hybrid technology in Maruti cars")
    assert "Tell me about the Ertiga" in qs("Tell me about Ertiga features fuel types variants")
    assert "7 seats" in qs("7 seater cars for my family")
    assert "NCAP" in qs("What is a 5 star BNCAP rating")


def test_slot_lookup_retries_then_uses_this_calls_recent_answer():
    import asyncio
    from agent.usecases import booking_flow as bf

    class Flaky:
        def __init__(self):
            self.calls = 0
            self.fail = False

        async def taken_slots(self, kind, date, location):
            self.calls += 1
            if self.fail:
                raise TimeoutError("sheet slow")
            return {"10:00"}

    from agent.usecases import slots

    d1, d2 = slots.open_dates()[0].isoformat(), slots.open_dates()[1].isoformat()  # not a fixed date: today's grid shrinks
    st = CallState(call_id="t", store=Flaky(), kb=KB)
    first = asyncio.run(bf.free_times(st, "test_drive", d1, "Kolkata - Park Street"))
    assert "10:00" not in first and "11:00" in first
    st.store.fail = True
    again = asyncio.run(bf.free_times(st, "test_drive", d1, "Kolkata - Park Street"))
    assert again == first and st.store.calls == 3  # two tries, then this call's earlier list
    try:
        asyncio.run(bf.free_times(st, "test_drive", d2, "Kolkata - Park Street"))
        assert False, "no earlier answer for this date, so it must report the failure"
    except TimeoutError:
        pass


def test_mileage_as_a_buying_priority_is_not_a_breakdown():
    from agent.guards import troubleshooting_topic
    assert troubleshooting_topic("Road conditions first, then budget and also the mileage.") is None
    assert troubleshooting_topic("Swift ka mileage kitna hai") is None
    assert troubleshooting_topic("मेरी गाड़ी का माइलेज कम हो गया है") == "low_mileage"


def test_failures_from_the_gate_run_stay_fixed():
    warranty = "Consumables like the clutch, brake discs and brake pads are not covered."
    g = Grounding("No current Maruti model lists a diesel engine. " + warranty, "", "Is diesel dangerous?")
    assert check("Diesel engines themselves are not unsafe, but they need different maintenance.", g)
    best = Grounding("", "", "Which Maruti car is the best?", last_user="Which Maruti car is the best?")
    assert check("I cannot tell you which one is the best, as that depends on your needs.", best)
    budget = Grounding("S-Presso Rs 3,49,900; Alto K10 Rs 3,69,900", "", "6 लाख के अंदर कौन सी cars हैं?")
    assert check("6 लाख के अंदर S-Presso और Alto K10 मिलती हैं।", budget) is None
    assert check("S-Presso लगभग 3.5 लाख से शुरू होती है।", budget) is None
    assert check("Swift 5 लाख से शुरू होती है।", budget)


def test_offer_as_a_verb_is_not_a_discount_question():
    qs = lambda q: " | ".join(e.question for e in KB.search(q))  # noqa: E731
    assert "What cars does Maruti Suzuki sell" in qs("What car models does Maruti Suzuki offer?")
    assert qs("Any offers or discount on the Swift?").startswith("Will the dealer confirm")


def test_engine_is_grounded_by_the_litre_and_hybrid_wording_of_the_source():
    """Real call: 'इसमें 2.0 litre strong hybrid और e-CVT engine है' was blocked because the source
    said '2.0 litre strong hybrid' without the word 'engine'."""
    src = "Invicto Zeta+ and Alpha+, all with the 2.0 litre strong hybrid and e-CVT."
    g = Grounding(src, "", "Invicto", last_user="Invicto के specifications")
    assert check("इसमें 2.0 litre strong hybrid और e-CVT engine है।", g) is None
    assert check("Invicto मध्ये 2.0 litre strong hybrid engine आहे.", g) is None
    # still blocked when the source says nothing of engines, fuel or litres
    assert check("The Invicto has a 3.0 litre diesel engine.", Grounding("Seats 7 or 8.", "", "Invicto", last_user="Invicto"))
