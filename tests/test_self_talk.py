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
