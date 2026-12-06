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
