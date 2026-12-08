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
