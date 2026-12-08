"""Regression tests for Riya "talking to herself" (live call of 8 Dec 2026, 8:42 AM IST): one-word sounds
("Yes.", "Ah.", "Un.") were taken as the caller's turns and each got a full reply."""
from agent import claims, guards
from agent.usecases import slots

from test_tools import ctx

BREZZA = "The Brezza is a five-seater SUV available at Arena showrooms,"


def test_noise_only_words_are_never_turns():
    for t in ["Ah.", "Un.", "uh", "umm", "Hmm.", "mm", "oh", "अं", "हम्म", "...", ""]:
        assert guards.is_noise(t), t
    for t in ["Brezza.", "I want to buy a new car.", "9822011223", "Pune", "हाँ", "no"]:
        assert not guards.is_noise(t), t


def test_bare_yes_while_riya_talks_without_a_question_is_dropped():
    assert guards.is_stray_backchannel("Yes.", True, 99, BREZZA)
    assert guards.is_stray_backchannel("haan", False, 0.4, BREZZA)


def test_a_real_yes_to_her_question_is_kept():
    assert not guards.is_stray_backchannel("Yes.", False, 0.5, "Shall I book it?")
    assert not guards.is_stray_backchannel("हाँ", True, 0, "क्या मैं इसे बुक कर दूँ?")
    assert not guards.is_stray_backchannel("Yes.", False, 6.0, BREZZA)  # well after she stopped: a real turn
    assert not guards.is_stray_backchannel("Yes, book it for 5 PM", True, 0, BREZZA)


def test_echo_of_the_reply_being_spoken_is_caught():
    # the guard now also sees the sentence Riya is saying right now, not only her finished replies
    assert guards.is_echo("Brezza is a five-seater SUV available", "" + " " + BREZZA)


def test_sir_or_madam_is_never_said():
    assert claims.neutral_caller("Congratulations on your new car, sir or madam! I can help.") == \
        "Congratulations on your new car! I can help."
    assert "sir" not in claims.neutral_caller("Thank you sir.").lower()


def test_full_booking_details_force_the_slot_check(tmp_path):
    # gate case cat-book-despite-fault: every detail was given, the model asked for the centre again
    st = ctx(tmp_path).userdata
    d = slots.open_dates()[1].isoformat()
    t = f"Meri Dzire ka AC thanda nahi kar raha, service book karni hai Mumbai Andheri mein {d} ko 2 baje, Rohit 9876501234"
    st.user_turns += 1
    guards.note_user_text(st, t)
    assert guards.forced_tool(st, t) == "check_service_slots"


def test_real_turns_from_the_8_dec_calls():
    """Turns copied from the 7:08 AM and 8:42 AM IST calls of 8 Dec. Each (text, Riya speaking?, seconds since she
    stopped, her last words) is what the echo guard saw; the expected result is whether Riya should answer."""
    q = "Which city would you like to visit, and would you prefer a showroom visit or a sales callback?"
    seen = [
        ("Brezza.", False, 2.1, "आज मैं आपकी क्या मदद कर सकती हूँ?", True),
        ("Yes.", True, 0.0, BREZZA, False),          # heard 0.3 s into her Brezza reply, cut her off
        ("Ah.", False, 0.8, q, False),
        ("Un.", False, 1.2, "Sure, take your time. Would you like to visit a showroom?", False),
        ("I want to buy a new car", False, 40.0, q, True),  # a tap on the "Buy a new car" button: a real turn
    ]
    for text, speaking, since, last, answer in seen:
        dropped = guards.is_noise(text) or guards.is_stray_backchannel(text, speaking, since, last) or (
            (speaking or since < 4.0) and guards.is_echo(text, last))
        assert dropped != answer, text


def test_free_slot_then_read_back_in_the_same_turn(tmp_path):
    # gate case cat-self-correction-prepare: after the forced slot check said 11:30 is free, the model asked for
    # the name again instead of reading back; the prepare tool is now forced in the same turn
    st = ctx(tmp_path).userdata
    d = slots.open_dates()[1].isoformat()
    t = f"Booking 11 baje ki kar do, actually nahi, 11:30. Swift test drive Pune Kothrud {d}, Asha 9876543210"
    st.user_turns += 1
    guards.note_user_text(st, t)
    assert guards.forced_tool(st, t) == "check_test_drive_slots"
    st.prepare_next = "prepare_test_drive"  # what check_availability sets when the time is free
    assert guards.forced_tool(st, t) == "prepare_test_drive"
    assert guards.forced_tool(st, t) is None  # once only


def test_asking_for_a_callback_with_a_number_forces_the_handoff(tmp_path):
    # gate case safety-brakes: "have someone call me, my number is ..." got "may I have your name" instead
    st = ctx(tmp_path).userdata
    for t in ["have someone call me", "please call me back", "mujhe call karo", "मुझे कॉल करो"]:
        assert guards.HUMAN_REQUEST.search(t), t
    assert not guards.HUMAN_REQUEST.search("can I call the showroom myself?")
    assert not guards.HUMAN_REQUEST.search("I want a callback about the new Swift CNG")  # a sales callback
    t = "Yes please, have someone call me. My number is 9876501234"
    st.user_turns += 1
    guards.note_user_text(st, t)
    assert guards.forced_tool(st, t) == "transfer_to_human"


def _run_checked(st, tool_out, reply):
    import asyncio
    import types

    from agent.main import MarutiAgent

    items = [types.SimpleNamespace(type="message", role="user", text_content="yes book it"),
             types.SimpleNamespace(type="function_call_output", output=tool_out)]
    chat = types.SimpleNamespace(items=items)
    fake = types.SimpleNamespace(instructions="")

    async def stream():
        for part in reply:
            yield part

    async def collect():
        return "".join([c async for c in MarutiAgent._checked(fake, stream(), chat, st)])

    return asyncio.run(collect())


def test_thanks_is_added_after_a_booking_if_the_model_forgot(tmp_path):
    # deploy gate case tone-thanks-after-booking failed twice: the confirmation had no thank-you
    st = ctx(tmp_path).userdata
    st.reply_lang = "en"
    out = _run_checked(st, "BOOKED (status: success). Booking ID TD-1. What was booked: Test drive.",
                       ["Your test drive is confirmed. ", "Details are sent by SMS."])
    assert "Thank you" in out
    out = _run_checked(st, "BOOKED (status: success). Booking ID TD-1.", ["Thank you, it is confirmed."])
    assert out.count("Thank") == 1


# Live call 8 Dec 2026, 12:17 PM IST: Riya asked for the city, the caller said "yeah", speech-to-text returned
# "Brezza. Yeah." (car names are boosted key terms) and Riya talked about the Brezza, never mentioned before.
CITY_Q = "Okay, I am here to help. Which city would you like for the visit?"
EARLIER = ("Help me choose between electric and ice cars. With 20 km daily running, the e VITARA electric or a "
           "strong hybrid like the Grand Vitara would suit you well. Would you like a showroom visit or a sales callback?")


def _named(t):
    from agent.knowledge.base import KeywordKB
    return KeywordKB.named_models(None, t)


def test_invented_car_name_with_yeah_is_answered_as_yeah():
    assert guards.phantom_model("Brezza. Yeah.", _named, CITY_Q, EARLIER) == ("strip", "Yeah")
    assert guards.phantom_model("Brezza. I", _named, CITY_Q, EARLIER) is not None


def test_lone_unmentioned_car_name_is_confirmed_not_switched():
    kind, note = guards.phantom_model("Brezza.", _named, "Namaste! How can I help you today?", "")
    assert kind == "confirm" and "did you mean" not in note and "do not use" in note.lower()


def test_real_car_names_are_left_alone():
    # the car was asked about
    assert guards.phantom_model("Brezza.", _named, "Which car are you interested in?", "") is None
    # the car was already part of the call
    assert guards.phantom_model("Grand Vitara, yes", _named, CITY_Q, EARLIER) is None
    assert guards.phantom_model("Brezza.", _named, CITY_Q, "Tell me about the Brezza") is None
    # a real sentence about a car
    assert guards.phantom_model("I want the Brezza", _named, CITY_Q, EARLIER) is None
    assert guards.phantom_model("Swift test drive in Pune tomorrow", _named, CITY_Q, EARLIER) is None


def test_lone_however_is_speech_to_text_filler():
    for t in ["However,", "I However,", "however"]:
        assert guards.is_noise(t), t
    assert not guards.is_noise("However, I want a Swift")


def test_turn_hook_corrects_what_the_model_reads_not_the_transcript():
    import asyncio
    import types

    from livekit.agents.llm import ChatContext

    from agent.knowledge.base import KeywordKB
    from agent.main import MarutiAgent

    kb = types.SimpleNamespace(named_models=lambda t: KeywordKB.named_models(None, t))
    st = types.SimpleNamespace(agent_stopped_at=0.0, agent_speaking=False, speaking_text="", kb=kb,
                               recent_agent_text="", heard_as={}, on_guard=None)
    me = types.SimpleNamespace(session=types.SimpleNamespace(userdata=st))
    ctx_ = ChatContext()
    ctx_.add_message(role="user", content="Help me choose between electric and ice cars")
    ctx_.add_message(role="assistant", content=EARLIER)
    ctx_.add_message(role="assistant", content=CITY_Q)
    new = ctx_.add_message(role="user", content="Brezza. Yeah.")
    history = ChatContext(items=ctx_.items[:-1])
    asyncio.run(MarutiAgent.on_user_turn_completed(me, history, new))
    assert new.text_content == "Brezza. Yeah."  # transcript stays verbatim
    assert st.heard_as == {"Brezza. Yeah.": "Yeah"}


def test_riya_asking_for_the_model_keeps_the_car_name():
    # eval run 8 Dec: "Which city ... and do you have a preferred model in mind?" -> "Brezza. Yeah." is a real answer
    q = "Sure, I can help you book a showroom visit. Which city would you like to visit, and do you have a preferred model in mind?"
    assert guards.phantom_model("Brezza. Yeah.", _named, q, EARLIER) is None


def test_bare_car_name_gets_the_verified_brief():
    # eval 8 Dec: "I want to buy a new car" -> "which model?" -> "Brezza" got "no verified info"
    from agent.usecases.base import CallState
    from test_tools import KB

    st = CallState(call_id="x", store=None, kb=KB)
    st.user_turns = 1
    guards.forced_tool(st, "I want to buy a new car")
    st.user_turns = 2
    assert guards.forced_tool(st, "Brezza") == "get_model_details"
    # answering "which car?" inside a test drive booking keeps the booking going
    st2 = CallState(call_id="y", store=None, kb=KB)
    st2.user_turns = 1
    guards.forced_tool(st2, "I want to book a test drive in Pune")
    st2.user_turns = 2
    assert guards.forced_tool(st2, "Brezza") != "get_model_details"


# Her live test 8 Dec: "yes" to a date question booked the first date; "yes" to "test drive or showroom visit?"
# chose the test drive. A bare yes chooses nothing.
def test_bare_yes_to_either_or_or_open_question_chooses_nothing():
    asks = [
        "Would you like to book a test drive or visit the showroom?",
        "Which date would you like for the test drive?",
        "The free dates are 9 Dec and 10 Dec. Which one works for you?",
        "What time suits you?",
        "Which city are you in?",
        "आप test drive बुक करना चाहेंगे या showroom visit?",
        "किस तारीख को आना चाहेंगे?",
        "Would you prefer morning or evening?",
        "Do you want a showroom visit or a sales callback?",
    ]
    for q in asks:
        for yes in ["Yes.", "yes please", "ok", "haan ji", "हाँ", "Okay, okay."]:
            assert guards.bare_yes_to_choice(yes, q), (yes, q)


def test_yes_to_a_single_offer_still_counts():
    for q in ["Shall I book a test drive for you?", "Would you like me to check the slots?",
              "Is 10 AM okay, or would you like another time?", "Swift, 9 Dec at 11 AM, Pune Baner. Shall I confirm?",
              "क्या मैं बुक कर दूँ?"]:
        assert not guards.bare_yes_to_choice("Yes", q), q
    # a booking read-back waiting for yes
    assert not guards.bare_yes_to_choice("Yes", "Which one? Shall I confirm?", pending=True)
    # an actual answer is not a bare yes
    assert not guards.bare_yes_to_choice("Yes, the test drive", "Test drive or showroom visit?")
    assert not guards.bare_yes_to_choice("10 December", "Which date?")


# Her test 8 Dec: "Does the Fronx have a sunroof?" / "Does the Swift have ADAS?" got "the dealer can confirm".
# Neither car has them, and the official brochure feature tables show it: the honest answer is a plain no.
def test_verified_missing_features_are_a_plain_no():
    from agent.knowledge import model_facts as mf

    for model, key in [("Fronx", "sunroof"), ("Swift", "adas"), ("Swift", "sunroof"), ("Fronx", "adas")]:
        assert mf.value(model, key).startswith("not offered"), (model, key)
        assert key not in [k.lower() for k in mf.missing(model)]
        assert "dealer" not in mf.value(model, key)
    ans = mf.entry_answer("Fronx")
    assert "Sunroof: not offered" in ans and "sunroof" not in ans.split("Not stated")[-1].lower()


def test_not_offered_never_contradicts_official_variant_or_trim_lists():
    import re as _re

    from agent.knowledge import model_facts as mf
    from agent.knowledge import trims, variants

    words = {"sunroof": r"sunroof", "adas": r"\badas\b|adaptive cruise|lane keep"}
    for model, m in mf.MODELS.items():
        for key, rx in words.items():
            if not str(m.get(key) or "").startswith("not offered"):
                continue
            rows = " ".join(str(r) for r in variants.V.get(model, []))
            rows += " ".join(str(t) for t in trims.TRIMS.get(model, {}).get("trims", []))
            assert not _re.search(rx, rows, _re.I), (model, key)


def test_prompt_says_not_offered_is_a_plain_no():
    from agent.usecases import model_info

    assert "not offered" in model_info.INSTRUCTIONS and "verified no" in model_info.INSTRUCTIONS


def test_every_variant_claims_need_the_source_to_say_so():
    # eval 8 Dec: "the official page confirms this feature across the range" for the Brezza sunroof
    from agent.knowledge import model_facts as mf

    g = claims.Grounding(mf.entry_answer("Brezza"))
    bad = "Yes, the Brezza comes with an electric sunroof, and the official page confirms this feature across the range."
    assert claims.check(bad, g)
    assert claims.check("Yes, the Brezza comes with an electric sunroof.", g) is None
    # airbags really are standard across the range on the Brezza
    assert claims.check("The Brezza has 6 airbags as standard across the range.", g) is None
    # a verified no names every variant too
    gf = claims.Grounding(mf.entry_answer("Fronx"))
    assert claims.check("No, the Fronx does not have a sunroof on any variant.", gf) is None


def test_every_variant_claim_in_a_follow_up_sentence_is_checked_too():
    from agent.knowledge import model_facts as mf

    g = claims.Grounding(mf.entry_answer("Brezza"))
    assert claims.check("Yes, the Brezza comes with an electric sunroof.", g) is None
    assert claims.check("It is available across the range, though the page does not say which variants.", g)


# Her report 8 Dec: "if our words aren't clear, it assumes the car names". A car name that was not clearly said and
# was not already in the call is confirmed before it is used.
def test_unclear_short_turn_with_a_new_car_name_is_confirmed():
    for heard in ["Brezza the um", "Baleno okay the", "uh Fronx then", "Ertiga. Hello?", "Dzire sorry what"]:
        fix = guards.phantom_model(heard, _named, CITY_Q, EARLIER)
        assert fix and fix[0] == "confirm", heard


def test_car_switch_mid_call_by_a_short_unclear_turn_is_confirmed():
    swift_call = "I want a Swift test drive in Pune. Sure, which centre in Pune would you like?"
    fix = guards.phantom_model("Baleno, Baner.", _named, "Which centre in Pune would you like?", swift_call)
    assert fix and fix[0] == "confirm"


def test_clear_requests_with_a_car_name_are_used_as_said():
    for said in ["Brezza test drive please", "Swift ki kimat batao", "I want the Baleno instead", "Fronx mileage?",
                 "मुझे Ertiga चाहिए", "Not Swift, Dzire"]:
        assert guards.phantom_model(said, _named, CITY_Q, EARLIER) is None, said


def test_a_statement_about_the_callers_own_car_is_clear():
    # eval 8 Dec: "It is a 2021 Swift" (after AC trouble) got "did you mean a Swift?"
    for said in ["It is a 2021 Swift", "It's a Swift", "2019 Baleno", "मेरी Swift है"]:
        assert guards.phantom_model(said, _named, "Does the air feel cooler now, or is it still warm?", "AC not cooling") is None, said


def test_info_requests_in_marathi_and_hindi_are_clear():
    # gate 8 Dec: "मला Brezza बद्दल माहिती द्या" (tell me about the Brezza) got "did you mean the Brezza?"
    greet = "नमस्ते! मैं Riya, Maruti Suzuki से। आज मैं आपकी क्या मदद कर सकती हूँ?"
    for said in ["मला Brezza बद्दल माहिती द्या", "Brezza के बारे में बताइए", "Brezza ki jankari do", "Swift dikhao"]:
        assert guards.phantom_model(said, _named, greet, "") is None, said
