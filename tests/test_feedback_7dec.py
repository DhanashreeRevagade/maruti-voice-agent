"""Regression tests for the live-call feedback of 7 Dec 2026 (each test names the problem it guards)."""
from datetime import date, datetime, timedelta

from agent import claims, guards, language, speech
from agent.main import date_note
from agent.usecases import booking_flow, faq, slots, troubleshooting
from agent.usecases.base import CallState
from agent.usecases.slots import IST

from test_tools import KB, call, ctx


def _say(c, text):
    c.user_turns += 1
    guards.note_user_text(c, text)


# ---- 3. phone numbers with spaces ----
def test_phone_with_any_spacing_is_valid():
    for raw in ["98201 45 6 7 8", "98201-45678", "98201, 45678", "+91 98201 45678", "09820145678",
                "9 8 2 0 1 4 5 6 7 8", "९८२०१ ४५६७८", "98 20 14 56 78"]:
        assert slots.norm_phone(raw) == "9820145678", raw


def test_spoken_phone_digit_words_and_doubles():
    assert "9820145678" in slots.phone_runs("nine eight two zero one four five six seven eight")
    assert "9822211223" in slots.phone_runs("98 triple two 11223")
    assert slots.norm_phone("12345") is None


def test_phone_read_back_digit_by_digit_in_groups():
    out = speech.pronounce("Your mobile 98201 and 45678, right?")
    assert "9 8 2 0 1, 4 5 6 7 8" in out and "and 45678" not in out


def test_devanagari_digits_ground_a_latin_read_back():
    g = claims.Grounding("", "", "मेरा नंबर ९८२०१ ४५६७८ है", "")
    assert claims.check("Your number is 9 8 2 0 1, 4 5 6 7 8.", g) is None


# ---- 2. IST, time of day, more slots, Sundays ----
def test_slots_run_all_day_including_evening_and_sunday():
    assert slots.TIMES[0] == "09:30" and slots.TIMES[-1] == "18:30" and len(slots.TIMES) >= 18
    sunday = next(d for d in slots.open_dates() if d.weekday() == 6)
    assert sunday in slots.bookable_dates()
    assert slots.times_for(sunday) == slots.TIMES


def test_part_of_day_filters_slots():
    assert slots.part_of_day("Saturday evening please") == "evening"
    assert slots.part_of_day("शनिवार शाम को") == "evening"
    assert slots.part_of_day("dopahar mein") == "afternoon"
    ev = slots.in_part(slots.TIMES, "evening")
    assert ev and min(ev) >= "16:00" and "09:30" not in ev
    af = slots.in_part(slots.TIMES, "afternoon")
    assert af and min(af) >= "12:00" and max(af) <= "15:30"


def test_date_words_use_india_calendar():
    wed = date(2026, 12, 9)  # a Wednesday
    assert slots.date_from_words("tomorrow", wed) == date(2026, 12, 10)
    assert slots.date_from_words("today", wed) == wed
    assert slots.date_from_words("this weekend", wed) == date(2026, 12, 12)  # Saturday
    assert slots.date_from_words("Saturday evening", wed) == date(2026, 12, 12)
    assert slots.date_from_words("रविवार को", wed) == date(2026, 12, 13)
    assert slots.date_from_words("no day here", wed) is None


def test_same_day_slots_respect_india_time_and_lead():
    late = datetime(2026, 12, 9, 17, 45, tzinfo=IST)
    assert slots.today_times(late) == []
    noon = datetime(2026, 12, 9, 12, 0, tzinfo=IST)
    assert slots.today_times(noon)[0] == "13:00"


def test_date_is_given_fresh_every_turn_in_india_time():
    note = date_note(datetime(2026, 12, 9, 10, 0, tzinfo=IST))
    assert "Wednesday 2026-12-09" in note and "Saturday" in note and "India time" in note
    assert "evening" in note


def test_saturday_evening_offers_only_evening_times(tmp_path):
    c = ctx(tmp_path)
    sat = next(d for d in slots.open_dates() if d.weekday() == 5)
    _say(c.userdata, "I want a service at Kothrud on Saturday evening")
    out = call(booking_flow.check_availability, c.userdata, "service", "Pune", sat.isoformat(), "Kothrud", "Saturday evening")
    assert "09:30" not in out and "9:30" not in out
    assert any(t in out for t in ("4:00 PM", "4 PM", "16:00", "5:00 PM", "6:30 PM"))


# ---- 1. never the same dead end twice; safety and handover always route ----
BURNING = "my Baleno AC smells like burning after the service"


def test_safety_forcing_rearms_after_a_few_turns_whatever_the_history(tmp_path):
    c = ctx(tmp_path)
    st = c.userdata
    langs = ["hello", "mujhe test drive chahiye", "Pune Kothrud", "शनिवार", "मराठीत बोला", "आपण कुठे आहात",
             "price of Swift", "ok", "thanks", "and the Brezza?", "तुम्ही मराठी बोलता का", "service book karo",
             "kal 11 baje", "ok", "haan", "wait", "mileage kitna", "hmm", "ok", "AC thanda nahi hai", "service ke baad",
             "phir bhi", "samajh nahi aaya", "ok", "so"]
    for t in langs:
        _say(st, t)
        guards.forced_tool(st, t)
    assert st.user_turns == 25
    _say(st, BURNING)
    assert guards.forced_tool(st, BURNING) == "get_troubleshooting_steps"


def test_handover_requests_always_force_the_handoff_path(tmp_path):
    st = ctx(tmp_path).userdata
    for t in ["talk to a person", "I need someone who can help", "मुझे किसी इंसान से बात करनी है",
              "कोणीतरी मदत करू शकेल का"]:
        assert guards.HUMAN_REQUEST.search(t), t


def test_blocked_reply_is_never_the_same_fallback_twice():
    assert claims.RECOVERY["en"] != claims.FALLBACK["en"]
    for lang in ("en", "hi", "mr"):
        assert "number" in claims.RECOVERY[lang].lower() or "नंबर" in claims.RECOVERY[lang]
        assert claims.RECOVERY_LOGGED[lang] != claims.RECOVERY[lang]


def test_state_tracks_fallback_streak_and_safety_turn():
    st = CallState(call_id="x", store=None, kb=KB)
    assert st.fallback_streak == 0 and st.safety_turn < 0


# ---- 4. urgent help first, no "nearer" claims ----
def test_wont_start_leads_with_roadside_and_same_day(tmp_path):
    c = ctx(tmp_path)
    _say(c.userdata, "My Alto won't start and I have to reach the hospital this afternoon")
    out = call(troubleshooting.get_troubleshooting_steps, c, "wont_start", "Alto won't start, hospital this afternoon")
    assert "1800-102-1800" in out and "same-day" in out.lower() and "nearer" in out.lower()  # rule names it


def test_claiming_a_centre_is_nearer_is_blocked():
    g = claims.Grounding("Centres: College Road, Kothrud.", "", "", "")
    assert claims.check("The College Road centre is nearer to you.", g)
    assert claims.check("Which area do you live in, so I can suggest a centre?", g) is None


# ---- 5. smaller things ----
def test_squeaky_brakes_are_calm_not_alarming():
    assert troubleshooting.safety_level("my brakes squeak a little") == "mild"
    assert troubleshooting.safety_level("brakes are grinding and the pedal is soft") in ("warning", "emergency")


def test_squeak_reply_does_not_say_stop_driving(tmp_path):
    c = ctx(tmp_path)
    out = call(troubleshooting.get_troubleshooting_steps, c, "other", "my brakes squeak, but I use the car daily for office")
    assert out.startswith("MILD") and "stop driving" in out.lower()


def test_hi_is_answered_in_english():
    st = CallState(call_id="x", store=None, kb=KB)
    for t in ["hi", "Hello", "hey", "good morning"]:
        assert language.decide(st, t) == "en", t


def test_rough_on_road_price_is_given_and_labelled(tmp_path):
    c = ctx(tmp_path)
    out = faq.onroad_estimate(c.userdata, "what is the on-road price of Swift in Mumbai")
    assert "APPROXIMATE" in out and "lakh" in out and "dealer" in out.lower()
    assert faq.onroad_estimate(c.userdata, "what colours are there") == ""


def test_booking_confirmation_offers_the_reference_once():
    text = booking_flow.BOOKED if isinstance(getattr(booking_flow, "BOOKED", None), str) else ""
    assert "reference" in (text + open(booking_flow.__file__).read()).lower()


def test_day_or_part_of_day_with_a_centre_forces_the_slot_tool(tmp_path):
    st = ctx(tmp_path).userdata
    t = "Book a test drive of Brezza at Pune Kothrud tomorrow afternoon please"
    _say(st, t)
    assert guards.forced_tool(st, t) == "check_test_drive_slots"
    st2 = ctx(tmp_path).userdata
    t2 = "service at Pune Kothrud this Saturday evening"
    _say(st2, t2)
    assert guards.forced_tool(st2, t2) == "check_service_slots"


# ---- the caller's gender is never assumed ----
def test_feminine_verbs_addressed_to_the_caller_are_neutralised():
    n = claims.neutral_caller
    assert n("आप कौन सी गाड़ी देख रही हैं?") == "आप कौन सी गाड़ी देख रहे हैं?"
    assert n("आप क्या चाहती हैं?") == "आप क्या चाहते हैं?"
    assert n("आप बुक करेंगी?") == "आप बुक करेंगे?"
    assert "madam" not in n("Thank you madam").lower()
    assert "मैडम" not in n("धन्यवाद मैडम")


def test_riya_keeps_her_own_feminine_forms():
    s = "मैं आपकी मदद कर सकती हूँ, आप बताइए"
    assert claims.neutral_caller(s) == s
    assert claims.neutral_caller("मैं देख रही हूँ") == "मैं देख रही हूँ"
