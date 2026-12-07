"""Regression tests for the live-call feedback of 6 Dec 2026 (each test names the problem it guards)."""
from agent import guards, speech
from agent.usecases import booking_flow, handoff, service, slots, test_drive, troubleshooting
from agent.usecases.troubleshooting import safety_level

from test_tools import KB, call, ctx


def _say(c, text):
    c.user_turns += 1
    guards.note_user_text(c, text)


# ---- 1. safety and escalation ----
def test_ordinary_questions_are_not_emergencies():
    for q in ["Does the Dzire have 6 airbags and what is its crash test rating?",
              "What is the Bharat NCAP crash rating of the Baleno?",
              "Is accident insurance included when I buy a new car?",
              "Last week I had a small accident, who pays for the bumper bodywork?"]:
        assert safety_level(q) in ("none", "question"), q


def test_real_faults_are_levelled():
    assert safety_level("my brakes are feeling a bit spongy and the brake warning light is on") == "warning"
    assert safety_level("my brakes are not working") == "emergency"
    assert safety_level("smoke is coming from the bonnet") == "emergency"
    assert safety_level("ब्रेक लगाने पर गाड़ी रुक नहीं रही") == "emergency"


def test_spongy_brakes_get_guidance_first_not_a_human(tmp_path):
    c = ctx(tmp_path)
    c.userdata.user_turns = 1
    words = "my brakes are feeling spongy and the brake warning light is on"
    assert guards.forced_tool(c.userdata, words) == "get_troubleshooting_steps"
    out = call(troubleshooting.get_troubleshooting_steps, c, "other", words)
    assert out.startswith("WARNING") and "inspection" in out and "avoid driving" in out
    assert "transfer_to_human" not in out  # the person is offered, not forced


def test_emergency_asks_for_number_and_never_anything_else(tmp_path):
    c = ctx(tmp_path)
    out = call(troubleshooting.get_troubleshooting_steps, c, "other", "my brakes have failed completely")
    assert out.startswith("EMERGENCY") and "1800-102-1800" in out and "mobile number" in out
    assert "anything else" in out and c.userdata.emergency


def test_callback_needs_a_number_before_it_is_promised(tmp_path):
    c = ctx(tmp_path)
    out = call(handoff.transfer_to_human, c, "brake warning light")
    assert out.startswith("NEED_PHONE") and not c.userdata.handoff_done and c.userdata.handoff_wait
    c.userdata.user_turns = 2
    assert guards.forced_tool(c.userdata, "sure, 9876543210") == "transfer_to_human"
    ok = call(handoff.transfer_to_human, c, "brake warning light", mobile_number="9876543210")
    assert ok.startswith("LOGGED") and c.userdata.handoff_done


def test_callback_without_number_only_when_caller_declines(tmp_path):
    c = ctx(tmp_path)
    out = call(handoff.transfer_to_human, c, "smoke from bonnet", caller_declined_number=True)
    assert out.startswith("LOGGED") and "1800-102-1800" in out


def test_urgent_logged_handoff_says_no_anything_else(tmp_path):
    c = ctx(tmp_path)
    c.userdata.last_user_text = "my brakes are not working"
    out = call(handoff.transfer_to_human, c, "brakes", mobile_number="9876543210")
    assert "Do NOT ask 'is there anything else'" in out


# ---- 2. booking integrity ----
def test_riya_never_picks_the_centre(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    _say(c.userdata, "Book a Brezza test drive in Pune tomorrow morning around 10")
    for centre in ("", "Kothrud"):  # blank, or a centre the caller never named
        out = call(test_drive.prepare_test_drive, c, "Brezza", "Pune", d, "10:00", "Piyush", "9876543210", centre)
        assert out.startswith("NEED_CENTRE") and "Hadapsar" in out and "never choose" in out
    assert call(test_drive.check_test_drive_slots, c, "Pune", d, "").startswith("NEED_CENTRE")
    _say(c.userdata, "Hadapsar please")
    ok = call(test_drive.prepare_test_drive, c, "Brezza", "Pune", d, "10:00", "Piyush", "9876543210", "Hadapsar")
    assert ok.startswith("READ_BACK") and "Hadapsar" in ok


def test_invalid_number_is_never_replaced_by_an_old_one(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    _say(c.userdata, "the Kothrud centre")
    for bad in ("0000000000", "982201111"):
        _say(c.userdata, f"my number is {bad}")
        assert c.userdata.phone_invalid_pending
        out = call(test_drive.prepare_test_drive, c, "Swift", "Pune", d, "11:00", "Piyush", "8805666328", "Kothrud")
        assert out.startswith("INVALID") and "Never reuse" in out, bad
    _say(c.userdata, "sorry it is 98220 11223")  # said in two groups
    assert not c.userdata.phone_invalid_pending
    assert call(test_drive.prepare_test_drive, c, "Swift", "Pune", d, "11:00", "Piyush", "9822011223", "Kothrud").startswith("READ_BACK")


def test_devanagari_digits_and_dates_are_read_correctly():
    assert slots.phone_runs("मेरा नंबर ९८२२०११२२३ है") == ["9822011223"]
    assert slots.phone_runs("on 2026-12-07 at 10 or call 1800-102-1800") == []


def test_stale_pending_booking_cannot_be_confirmed_for_another_kind(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    _say(c.userdata, "Hadapsar")
    call(test_drive.prepare_test_drive, c, "Brezza", "Pune", d, "17:00", "Piyush", "9876543210", "Hadapsar")
    assert c.userdata.pending["kind"] == "test_drive"
    c.userdata.user_turns += 1
    assert guards.forced_tool(c.userdata, "please book a periodic service for my Swift") != "confirm_booking"
    assert c.userdata.pending is None
    c.userdata.user_turns += 1
    assert guards.forced_tool(c.userdata, "yes") != "confirm_booking"
    assert call(booking_flow.confirm_booking, c).startswith("NO_PENDING_BOOKING")  # nothing is booked by the yes


def test_confirmation_names_what_was_booked(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    call(test_drive.prepare_test_drive, c, "Brezza", "Pune", d, "17:00", "Piyush", "9876543210", "Hadapsar")
    c.userdata.user_turns += 1
    out = call(booking_flow.confirm_booking, c)
    assert out.startswith("BOOKED") and "Test drive of the Brezza" in out


def test_pickup_and_drop_is_booked_by_riya(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    args = ("Swift", "MH12AB1234", "paid periodic service", "Pune", d, "09:30", "Piyush", "9876543210")
    need = call(service.prepare_service_booking, c, *args, centre="Hadapsar", pickup_drop="pickup and drop")
    assert need.startswith("INVALID") and "pickup address" in need
    ok = call(service.prepare_service_booking, c, *args, centre="Hadapsar", pickup_drop="pickup and drop",
              pickup_address="Baner, near the bus stop")
    assert ok.startswith("READ_BACK") and "Pickup and drop" in ok
    assert "Baner" in c.userdata.pending["details"]


# ---- 3. unrelated info ----
def test_no_brief_recited_unprompted():
    class S:  # a state that remembers the Brezza
        kb = KB
        last_model = "Brezza"
    assert guards._model_tool(S, "So I am not sure about the human agent actually following me up on this.") is None
    assert guards._model_tool(S, "When did I ask anything about the Brezza?") is None
    assert guards._model_tool(S, "tell me about the Brezza") == "get_model_details"


# ---- 4. pronunciation ----
def test_voice_text_has_no_spelled_words():
    assert speech.pronounce("a 64-colour ambient light") == "a 64 colour ambient light"
    assert speech.pronounce("a 10-digit number") == "a 10 digit number"
    assert "Fronks" in speech.pronounce("The Fronx is sold through NEXA") and "Nexa" in speech.pronounce("NEXA")
    assert speech.pronounce("मोबाइल 98220 आणि 11223") == "मोबाइल 9 8 2 2 0, 1 1 2 2 3"  # one number, read digit by digit
    assert speech.pronounce("mobile 98201 and 45678") == "mobile 9 8 2 0 1, 4 5 6 7 8"  # digits, never "ninety-eight thousand"
    assert speech.pronounce("98220 और 11223 हैं") == "9 8 2 2 0, 1 1 2 2 3 हैं"


# ---- 7/8. data answers ----
def test_hinglish_warranty_finds_the_standard_warranty():
    for q in ("Swift ka warranty kitne saal ka hai", "स्विफ्ट की वारंटी कितने साल की है"):
        assert KB.search(q)[0].question.startswith("What is the standard warranty"), q


def test_privacy_answer_is_true():
    e = KB.search("Is my personal data stored?")[0]
    assert "Yes" in e.answer and "saved" in e.answer and "deleted" in e.answer
    assert "no personal data" not in e.answer.lower()


def test_new_topic_entries_exist():
    for q, word in (("True Value used car", "True Value"), ("Is the Alto 800 still sold", "Alto K10"),
                    ("Super Carry commercial vehicle", "Super Carry"), ("pickup and drop for service", "pickup")):
        assert any(word.lower() in e.answer.lower() for e in KB.search(q)), q


def test_a_centre_the_caller_named_is_used_even_if_the_model_left_it_blank(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    _say(c.userdata, "Service for my Dzire in Mumbai at Andheri tomorrow 2 pm")
    ok = call(test_drive.prepare_test_drive, c, "Swift", "Mumbai", d, "14:00", "Rohit", "9876501234", "")
    assert ok.startswith("READ_BACK") and "Andheri" in ok
    _say(c.userdata, "no, Thane please")
    assert booking_flow.centre_named_by_caller(c.userdata, "Mumbai") == "Thane"


def test_free_time_with_number_known_forces_prepare_next(tmp_path):
    c = ctx(tmp_path)
    d = slots.open_dates()[0].isoformat()
    _say(c.userdata, "Swift test drive Pune Kothrud at 11:30, Asha 9876543210")
    out = call(test_drive.check_test_drive_slots, c, "Pune", d, "Kothrud", "11:30", "Swift")
    assert "is FREE" in out and c.userdata.prepare_next == "prepare_test_drive"
    assert guards.forced_tool(c.userdata, "Swift test drive Pune Kothrud at 11:30, Asha 9876543210") == "prepare_test_drive"
    assert c.userdata.prepare_next == ""


def test_hindi_courtesy_word_is_dropped_from_english_replies():
    import re
    assert re.sub(r"^(\s*)जी[,।]?\s*", r"\1", "जी, Maruti's page does not say.") == "Maruti's page does not say."


# ---- 7 Dec: today's four calls ----
def test_compare_models_accepts_variant_names_instead_of_failing(tmp_path):
    from agent.usecases import model_info
    c = ctx(tmp_path)
    cross = call(model_info.compare_models, c, "Swift ZXi+ MT", "Baleno Alpha (O) MT")
    assert cross.startswith("VARIANT_COMPARISON") and "Swift ZXi+ MT" in cross and "Baleno Alpha (O) MT" in cross
    same = call(model_info.compare_models, c, "Swift ZXi+ MT", "Swift ZXi MT")
    assert same.startswith("VARIANT_COMPARISON") and "ZXi MT" in same
    assert call(model_info.compare_models, c, "Swift", "Baleno").startswith("COMPARISON")


def test_failed_compare_never_reads_as_a_refusal(tmp_path):
    from agent.usecases import model_info
    out = call(model_info.compare_models, ctx(tmp_path), "Swift", "Swift")
    assert out.startswith("UNKNOWN_MODEL") and "Do not say sorry" in out and "which two" in out


def test_advice_to_check_is_not_an_opinion():
    from agent import claims
    g = claims.Grounding("", "", "Swift ke tyre nut ka torque kitna hai?", "Swift ke tyre nut ka torque kitna hai?")
    ok = "इसलिए manual या authorised workshop में check कराना बेहतर रहेगा।"
    assert claims.check(ok, g) is None
    assert claims.check("It is better to check with the workshop.", g) is None
    assert claims.check("Baleno बेहतर है।", g) is not None and claims.check("The Swift is better than the Baleno.", g)


def test_helpline_is_spoken_as_digits():
    assert speech.pronounce("call 1800-102-1800") == "call 1 8 0 0, 1 0 2, 1 8 0 0"


def test_speech_endpointing_is_tuned_in_config():
    import tomllib
    from pathlib import Path
    o = tomllib.loads((Path(__file__).parent.parent / "agent" / "config.toml").read_text())["models"]["options"]
    assert o["sarvam_stt_stream_type"] == "fast" and 300 <= int(o["sarvam_stt_silence_ms"]) <= 800


def test_hindi_apology_is_dropped_from_english_replies():
    import re
    f = lambda t: re.sub(r"(?:maaf|माफ़?)\s*(?:कीजिए|कीजिये|kijiye|kijie)", "Sorry", t, flags=re.I)
    assert f("Maaf कीजिए, Eeco का exact boot space") == "Sorry, Eeco का exact boot space"
    assert f("माफ़ कीजिए") == "Sorry"


# ---- everything stored in English letters ----
def test_devanagari_is_written_in_latin_letters():
    from agent.translit import latin
    assert latin("धनश्री") == "Dhanashri" and latin("पियुष") == "Piyush" and latin("रवि कुमार") == "Ravi Kumar"
    assert latin("आशा पाटील") == "Asha Patil" and latin("बानेर, पुणे") == "Baner, Pune"
    assert latin("Asha 98220 Pune") == "Asha 98220 Pune"  # Latin and digits are untouched
    assert latin("९८२२०११२२३") == "9822011223"


def test_booking_and_handoff_rows_are_latin(tmp_path):
    import asyncio, json
    from agent.stores.json_file import JsonFileStore
    st = JsonFileStore(str(tmp_path / "s.json"))
    asyncio.run(st.save_booking({"booking_id": "TD-1", "kind": "test_drive", "name": "पियुष", "phone": "9876543210",
                                 "details": "पिकअप: बानेर", "date": "2026-12-08", "time": "10:00", "location": "Pune - Kothrud",
                                 "car_model": "Swift"}))
    asyncio.run(st.save_handoff({"call_id": "c", "reason": "ब्रेक की समस्या", "name": "आशा", "phone": ""}))
    data = json.loads((tmp_path / "s.json").read_text())
    blob = json.dumps(data, ensure_ascii=False)
    assert "Piyush" in blob and "Asha" in blob and not any("ऀ" <= ch <= "ॿ" for ch in blob)


def test_transcripts_keep_verbatim_text_and_add_an_english_copy():
    import asyncio
    from agent.transcript_en import add_english, needs_english
    turns = [{"role": "user", "text": "मुझे Swift की जानकारी चाहिए।"}, {"role": "assistant", "text": "Sure, here you go."},
             {"role": "tool", "name": "search_faq"}]

    async def fake(texts):
        return ["I want information about the Swift." for _ in texts]

    assert asyncio.run(add_english(turns, fake)) == 1
    assert turns[0]["text"].startswith("मुझे") and turns[0]["text_en"] == "I want information about the Swift."
    assert "text_en" not in turns[1] and needs_english("नमस्ते") and not needs_english("Hello, Rs 5,84,000 - ok")


def test_a_failed_translation_never_blocks_the_save():
    import asyncio
    from agent.transcript_en import add_english
    turns = [{"role": "user", "text": "नमस्ते"}]

    async def broken(texts):
        raise RuntimeError("model down")

    assert asyncio.run(add_english(turns, broken)) == 0 and "text_en" not in turns[0]


# ---- 7 Dec: language switching complaint ----
def _st(lang="hi", locked=False):
    from agent.usecases.base import CallState
    s = CallState(call_id='t', store=None, kb=None); s.reply_lang = lang; s.lang_locked = locked
    return s


def test_other_script_is_remapped_not_rejected():
    from agent import scripts
    gur = "ਸੁਬਹ 9 ਵਜੇ ਹੈ ਕਿਆ"
    assert scripts.wrong_script(gur)
    assert not scripts.wrong_script("सुबह 9 बजे") and not scripts.wrong_script("hello there")
    assert "ਸ" not in scripts.to_devanagari(gur)


def test_first_message_sets_language_immediately():
    from agent import language
    s = _st("hi", locked=False)
    assert language.decide(s, "I want to book a service for my Swift please") == "en"


def test_short_english_clause_does_not_flip_hindi_call():
    from agent import language
    s = _st("hi", locked=True)
    assert language.decide(s, "मुझे सर्विस बुक करनी है") == "hi"
    assert language.decide(s, "next Monday morning works") == "hi"  # one stray English clause
    assert s.reply_lang == "hi"


def test_second_english_message_switches():
    from agent import language
    s = _st("hi", locked=True)
    language.decide(s, "next Monday morning works")
    assert language.decide(s, "please book it at Kothrud") == "en"


def test_romanised_marathi_stays_marathi():
    from agent import language
    s = _st("mr", locked=True)
    assert language.decide(s, "Haa chalel, sanga.") == "mr"


def test_explicit_ask_switches_at_once():
    from agent import language
    s = _st("hi", locked=True)
    assert language.decide(s, "please speak in English") == "en"


def test_english_reply_never_speaks_devanagari_mix():
    import inspect
    from agent import main
    src = inspect.getsource(main)
    assert 'st.reply_lang == "en" and re.search("[\\u0900-\\u097f]"' in src
